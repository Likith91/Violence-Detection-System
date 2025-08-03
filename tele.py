import os
import cv2
import time
import threading
import numpy as np
import pyttsx3
import telepot  # Telegram bot library
from flask import Flask, render_template, Response, request, redirect, url_for, flash, jsonify
from tensorflow.keras.models import load_model
from tensorflow.keras.optimizers import Adam

app = Flask(__name__)
app.secret_key = "your_secret_key_here"  # Used for flash messages

# Folder to store uploaded videos
UPLOAD_FOLDER = os.path.join(os.getcwd(), 'uploads')
if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'avi', 'mp4', 'mov', 'mkv'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# Global variables for alerts and frame storage
latest_prediction = "Non-Violence"
buzzer_triggered = False
telegram_alert_triggered = False  # Replaces email_triggered
last_frame = None  # Will hold the last processed frame

# Variable to track consecutive violence detections
consecutive_violence_count = 0
VIOLENCE_THRESHOLD = 4  # Number of consecutive detections needed to trigger alert

# Load the trained model (ensure your model file is present)
model = load_model('violence_detection_model_best.h5', compile=False)
model.compile(optimizer=Adam(), loss='binary_crossentropy', metrics=['accuracy'])

def predict_frame_class(frame, model):
    """
    Resize, normalize, and predict the class for a given frame.
    Returns "Violence" or "Non-Violence".
    """
    frame_resized = cv2.resize(frame, (224, 224))
    frame_resized = np.array(frame_resized, dtype=np.float32) / 255.0
    frame_resized = np.expand_dims(frame_resized, axis=0)  # Add batch dimension
    prediction = model.predict(frame_resized)
    return "Violence" if np.argmax(prediction) == 0 else "Non-Violence"

def trigger_buzzer():
    """
    Trigger the buzzer using pyttsx3 to announce "violence detected" twice.
    Runs in its own thread so that video streaming is not blocked.
    """
    global buzzer_triggered
    print("Buzzer triggered!")
    engine = pyttsx3.init()
    engine.say("violence detected")
    engine.runAndWait()
    engine.say("violence detected")
    engine.runAndWait()
    # Cooldown period of 5 seconds prevents multiple rapid triggers.
    time.sleep(5)
    buzzer_triggered = False

def get_time():
    """Return the current time as a formatted string."""
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())

def send_telegram_alert(image_path):
    """
    Send a Telegram message and photo alert when violence is detected.
    """
    global telegram_alert_triggered
    print("Attempting to send Telegram alert...")
    try:
        # You can adjust these values as needed:
        location = "Cam_1"  # Replace with actual location if available
        time_moment = get_time()
        # Replace the token and chat_id with your bot's token and target chat id.
        bot = telepot.Bot('YOUR_BOT_TOKEN_HERE')  # Replace with your token
        chat_id = 1190632579  # For example, a group chat id
        bot.sendMessage(chat_id, f"VIOLENCE ALERT!!\nLOCATION: {location}\nTIME: {time_moment}")
        with open(image_path, 'rb') as photo:
            bot.sendPhoto(chat_id, photo)
        print("Telegram alert sent successfully.")
    except Exception as e:
        print(f"Error sending Telegram alert: {e}")
    # Cooldown period (e.g., 60 seconds) to avoid repeated alerts.
    time.sleep(60)
    telegram_alert_triggered = False

def generate_frames(video_path):
    """
    Process the video frame by frame: overlay the predicted class text,
    update the global latest_prediction and last_frame,
    and yield each JPEG-encoded frame.
    """
    global latest_prediction, last_frame
    cap = cv2.VideoCapture(video_path)
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break

        # Save the current frame for alert capture later.
        last_frame = frame.copy()

        # Predict the class and update the global variable.
        frame_class = predict_frame_class(frame, model)
        latest_prediction = frame_class

        # Overlay the prediction on the frame.
        cv2.putText(frame, f"Class: {frame_class}", (20, 40),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
        
        # Encode the frame as JPEG.
        ret, buffer = cv2.imencode('.jpg', frame)
        if not ret:
            continue
        frame_bytes = buffer.tobytes()

        yield (b'--frame\r\n'
               b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    
    cap.release()

# Single-page route that always shows the upload form at the top.
# If a video has been uploaded, the video stream appears below.
@app.route('/', methods=['GET'])
def index():
    video_filename = request.args.get('video_filename', default=None, type=str)
    return render_template('index1.html', video_filename=video_filename)

# Video upload route.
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
        # Redirect back to the same page with video_filename as a parameter.
        return redirect(url_for('index', video_filename=video_filename))
    else:
        flash('Unsupported file type. Allowed types: ' + ', '.join(ALLOWED_EXTENSIONS))
        return redirect(url_for('index'))

# Video streaming endpoint.
@app.route('/video_feed/<video_filename>')
def video_feed(video_filename):
    video_path = os.path.join(app.config['UPLOAD_FOLDER'], video_filename)
    return Response(generate_frames(video_path),
                    mimetype='multipart/x-mixed-replace; boundary=frame')

# Endpoint to get the current prediction.
# Also triggers the buzzer and Telegram bot alerts (each in a separate thread)
# when violence is detected for a number of consecutive frames.
@app.route('/get_prediction')
def get_prediction():
    global latest_prediction, buzzer_triggered, telegram_alert_triggered, last_frame, consecutive_violence_count

    if latest_prediction == "Violence":
        consecutive_violence_count += 1
        print(f"Consecutive violence count: {consecutive_violence_count}")
        if consecutive_violence_count >= VIOLENCE_THRESHOLD:
            if not buzzer_triggered:
                buzzer_triggered = True
                threading.Thread(target=trigger_buzzer).start()
            if not telegram_alert_triggered and last_frame is not None:
                telegram_alert_triggered = True
                image_path = "alert.jpg"
                # Save the snapshot to a file.
                cv2.imwrite(image_path, last_frame)
                threading.Thread(target=send_telegram_alert, args=(image_path,)).start()
    else:
        # Reset counter if a non-violence frame is detected
        consecutive_violence_count = 0

    return jsonify({"prediction": latest_prediction})

if __name__ == '__main__':
    app.run(debug=True)
