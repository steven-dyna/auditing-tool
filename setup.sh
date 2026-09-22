#!/bin/bash

echo "\n\nInstalling dependencies..."
pip3 install pandas
pip3 install -r requirements.txt && printf '\n\n\033[32mProject dependencies installed successfully.\033[0m\n\n'
