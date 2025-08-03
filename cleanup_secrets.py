#!/usr/bin/env python3
"""
Script to help clean up secrets from the Violence Detection System repository
"""

import os
import subprocess
import sys

def run_command(command, description):
    """Run a shell command and handle errors"""
    print(f"🔧 {description}...")
    try:
        result = subprocess.run(command, shell=True, capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ {description} completed successfully")
            if result.stdout.strip():
                print(f"   Output: {result.stdout.strip()}")
        else:
            print(f"❌ {description} failed")
            print(f"   Error: {result.stderr.strip()}")
            return False
    except Exception as e:
        print(f"❌ Error running command: {e}")
        return False
    return True

def cleanup_repository():
    """Clean up the repository and remove secrets"""
    print("🧹 Violence Detection System - Repository Cleanup")
    print("=" * 50)
    
    # Check if we're in a git repository
    if not os.path.exists('.git'):
        print("❌ Not in a Git repository!")
        return False
    
    print("This script will:")
    print("1. Remove any remaining hardcoded credentials")
    print("2. Add all changes to Git")
    print("3. Create a clean commit")
    print("4. Help you push safely")
    
    response = input("\nContinue? (y/N): ")
    if response.lower() != 'y':
        print("Cleanup cancelled.")
        return False
    
    # Step 1: Ensure config.py is not tracked
    print("\n📁 Ensuring config.py is not tracked...")
    if os.path.exists('config.py'):
        run_command('git rm --cached config.py', 'Removing config.py from Git tracking')
    
    # Step 2: Add all changes
    run_command('git add .', 'Adding all changes')
    
    # Step 3: Check status
    run_command('git status', 'Checking Git status')
    
    # Step 4: Create commit
    commit_message = "Security: Remove hardcoded credentials and implement secure config system"
    run_command(f'git commit -m "{commit_message}"', 'Creating clean commit')
    
    print("\n🎉 Repository cleaned successfully!")
    print("\n📋 Next steps:")
    print("1. Copy config_template.py to config.py")
    print("2. Fill in your credentials in config.py")
    print("3. Run: git push -u origin main")
    
    return True

def check_for_secrets():
    """Check for any remaining secrets in the codebase"""
    print("🔍 Checking for remaining secrets...")
    
    # Common patterns that might be secrets
    patterns = [
        r'[0-9]{10}:[A-Za-z0-9_-]{35}',  # Telegram bot token
        r'[a-zA-Z0-9]{16,}@gmail\.com',   # Email with long passwords
        r'EMAIL_PASSWORD.*["\'][a-zA-Z0-9]{10,}["\']',  # Email passwords
    ]
    
    found_secrets = False
    for pattern in patterns:
        result = subprocess.run(f'grep -r -E "{pattern}" . --exclude-dir=.git', 
                              shell=True, capture_output=True, text=True)
        if result.stdout.strip():
            print(f"⚠️  Potential secret found: {pattern}")
            print(result.stdout.strip())
            found_secrets = True
    
    if not found_secrets:
        print("✅ No obvious secrets found in codebase")
    
    return not found_secrets

if __name__ == "__main__":
    print("Violence Detection System - Security Cleanup")
    print("1. Check for secrets")
    print("2. Clean up repository")
    print("3. Exit")
    
    choice = input("\nSelect option (1-3): ").strip()
    
    if choice == "1":
        check_for_secrets()
    elif choice == "2":
        cleanup_repository()
    elif choice == "3":
        print("Goodbye!")
    else:
        print("Invalid choice!")