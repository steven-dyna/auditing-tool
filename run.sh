#!/bin/bash

echo "Installing dependencies..."
python3 -m pip install flask requests python-dotenv

echo "Starting app..."
python3 app.py
