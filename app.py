import os
import cv2
import time
import threading
import numpy as np
import pyttsx3
from flask import Flask, render_template, Response, request, redirect, url_for, flash, jsonify
from tensorflow.keras.models import load_model
from tensorflow.keras.optimizers import Adam

app = Flask(__name__)
app.secret_key = "your_secret_key_here"  # For flash messages

# Folder to store uploaded videos
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'avi', 'mp4', 'mov', 'mkv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Global variables for latest prediction and buzzer state
latest_prediction = "Non-Violence"
buzzer_triggered = False

# Load the trained model
model = load_model('violence_detection_model_best.h5', compile=False)
model.compile(optimizer=Adam(), loss='binary_crossentropy', metrics=['accuracy'])

# Function to predict the class of each frame
def predict_frame_class(frame, model):
    # Resize and normalize the frame
    frame_resized = cv2.resize(frame, (224, 224))
    frame_resized = np.array(frame_resized, dtype=np.float32) / 255.0
    frame_resized = np.expand_dims(frame_resized, axis=0)  # Add batch dimension
    prediction = model.predict(frame_resized)
    
    # Predict the class (0 = Violence, 1 = Non-Violence)
    if np.argmax(prediction) == 0:
        return "Violence"
    else:
        return "Non-Violence"

# Function to trigger the buzzer using pyttsx3 (runs in a separate thread)
def trigger_buzzer():
    global buzzer_triggered
    print("Buzzer triggered!")
    engine = pyttsx3.init()
    # Announce "violence detected" twice.
    engine.say("violence detected")
    engine.runAndWait()
    engine.say("violence detected")
    engine.runAndWait()
    # Cooldown period to prevent repeated buzzer triggers (e.g., 5 seconds)
    time.sleep(5)
    buzzer_triggered = False

# Generator function to process video frames and yield them as JPEG images
def generate_frames(video_path):
    global latest_prediction
    cap = cv2.VideoCapture(video_path)
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # Get prediction and update the global variable
        frame_class = predict_frame_class(frame, model)
        latest_prediction = frame_class

        # Overlay the prediction text on the frame
        cv2.putText(frame, f"Class: {frame_class}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        # Encode the frame as JPEG
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        frame_bytes = buffer.tobytes()

        # Yield the output frame in byte format using multipart format
        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    
    cap.release()

# Route for the home page with the upload form
@app.route('/', methods=['GET'])
def index():
    return render_template('index.html')

# Route to handle video upload
@app.route('/upload', methods=['POST'])
def upload_video():
    if 'video' not in request.files:
        flash('No video part in the request.')
        return redirect(url_for('index'))
    
    file = request.files['video']
    if file.filename == '':
        flash('No file selected.')
        return redirect(url_for('index'))
    
    if file and allowed_file(file.filename):
        video_filename = file.filename
        video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
        file.save(video_path)
        return redirect(url_for('video', video_filename=video_filename))
    else:
        flash('Unsupported file type. Allowed types: ' + ', '.join(ALLOWED_EXTENSIONS))
        return redirect(url_for('index'))

# Route for the video dashboard page
@app.route('/video/<video_filename>')
def video(video_filename):
    return render_template('video.html', video_filename=video_filename)

# Route to stream the video frames to the dashboard
@app.route('/video_feed/<video_filename>')
def video_feed(video_filename):
    video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    return Response(generate_frames(video_path),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# New route to return the latest prediction as JSON.
# Also, if violence is detected and the buzzer is not already triggered,
# the buzzer is triggered in a separate thread.
@app.route('/get_prediction')
def get_prediction():
    global latest_prediction, buzzer_triggered
    if latest_prediction == "Violence" and not buzzer_triggered:
        buzzer_triggered = True
        threading.Thread(target=trigger_buzzer).start()
    return jsonify({"prediction": latest_prediction})

if __name__ == '__main__':
    app.run(debug=True)
