#!/usr/bin/env python3
# Version 0.3 Jan 25
# the script scans a letter, rotates it until your language is detected.
# the text is read and filtered, abbreviations are expanded. Numbers
# are converted so that they are read out slowly or individually
# and then converted into speech

import sys
sys.path.append('/opt/micesttm/share')

import subprocess
import os
import time
import re
import cv2
import pytesseract
import numpy as np
import langdetect
import configparser

# read micesttm.ini
home_directory = os.path.expanduser("~")
config_file_path = home_directory + '/.config/micesttm/micesttm.ini'

config = configparser.ConfigParser()
config.read(config_file_path)

language = config['language']['scanner_language']
tesseract_language = config['language']['tesseract_language']
HomePath = home_directory + config['scanner']['outputDir']
outputText = config['scanner']['outputText']


original = os.path.join(HomePath, config['scanner']['original'])
original_rotate = os.path.join(HomePath, config['scanner']['original_rotate'])
rotate_invert = os.path.join(HomePath, config['scanner']['rotate_invert'])
say_scan_letter = config['scanner']['say_scan_letter']
say_error_no_scanner_found = config['scanner']['say_error_no_scanner_found']
say_please_wait = config['scanner']['say_please_wait']
say_path_not_found = config['scanner']['say_path_not_found']
os.system("rm + " + HomePath + "/" + outputText + ".wav")

# ----------------------------------------------------------------------


# Mice mini Imports
import say
#
if os.path.isdir(HomePath) == False:
	say.raw(say_path_not_found)
	quit()

def execute_command(command):
    try:
    
        result = subprocess.run(command, shell=True, check=True, text=True, capture_output=True)
        
        output = result.stdout
        return output, None
    except subprocess.CalledProcessError as e:
        error_message = e.stderr
        return None, error_message

def get_skew_angle(image):
	gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
	blurred = cv2.GaussianBlur(gray, (5, 5), 0)
	_, binary = cv2.threshold(blurred, 150, 255, cv2.THRESH_BINARY_INV)
	kernel = np.ones((5, 5), np.uint8)
	binary = cv2.morphologyEx(binary, cv2.MORPH_CLOSE, kernel)

	coords = np.column_stack(np.where(binary > 0))
	if coords.size == 0:
		return 0

	angle = cv2.minAreaRect(coords)[-1]

	if angle < -45:
		angle = -(90 + angle)
	else:
		angle = -angle	
	return angle
		
def rotate_image(image, angle):
	(h, w) = image.shape[:2]
	center = (w // 2, h // 2)
	M = cv2.getRotationMatrix2D(center, angle, 1.0)
	rotated = cv2.warpAffine(image, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
	return rotated

def validate_text(text):
	try:
		lang = langdetect.detect(text)
		if lang == language:
			return True
	except Exception as e:
		print(e)
	return False

def add_commas_to_digits(text):
	def replace_digit(match):
		digit = match.group()
		if len(digit) > 4:
			return ". ".join(digit)
		else:
			return digit
	modified_text = re.sub(r'\d+', lambda m: replace_digit(m), text)
	return modified_text

def read_scanner():
	say.raw(say_scan_letter)
	
	command = "scanimage --format=png --resolution=300 --mode=color -l 0 -t 0 -x 215 -y 297 --mode Gray --depth 16 --resolution 300 --calibration-cache=yes --brightness 100 > " + original
	output, error = execute_command(command)

	print(error)
	if error!=None:
		say.raw(say_error_no_scanner_found)
		time.sleep(5)
		quit()
		
	image = cv2.imread(original)

	for attempt in range(3):
		text = pytesseract.image_to_string(image, lang=tesseract_language)
		print(text)
		if validate_text(text):
			say.raw(say_please_wait)

			os.system('echo "' + text + '" >' + HomePath + "/" + outputText)
			cv2.imwrite(original_rotate, image)
			inverted_image = cv2.bitwise_not(image)
			cv2.imwrite(rotate_invert, inverted_image)

			return text

		say.raw(say_please_wait)
		image = rotate_image(image, 180)
	quit()


lines = read_scanner()

lines =  re.sub(r'(\d+,\d+)\s+(\d+,\d+)', r'\1 und \2', lines) # 23,4 23,4 convert to 23,3 - 23,3
lines = re.sub(r'(?<=\d) (?=\d)', '', lines) # 3443 34 23 convert to 34433423

lines = add_commas_to_digits(lines)

text = ''
for line in lines:
	if not line:
		continue
	text=text + line
	
print(text)


say.raw(text)

