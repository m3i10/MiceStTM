#!/usr/bin/env python3
import sys
sys.path.append('/opt/micesttm/share')

import time
#import subprocess
import re
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import say
import configparser

# read micesttm.ini
home_directory = os.path.expanduser("~")
config_file_path = home_directory + '/.config/micesttm/micesttm.ini'

config = configparser.ConfigParser()
config.read(config_file_path)

path = config['file_read__watcher']['path_to_watch']
path = path.replace('$HOME', home_directory)

#-----------------------------------------------------------------------------------------------
import my_watchdog
my_watchdog.program_name(os.path.basename(__file__))
#-----------------------------------------------------------------------------------------------


class MyHandler(FileSystemEventHandler):
	def on_modified(self, event):
		if not event.is_directory:
			print(f'{event.src_path} was changed.')
			self.start_program(event.src_path)

	def on_created(self, event):
		if not event.is_directory:
			print(f'{event.src_path} was created.')
			self.start_program(event.src_path)

	def on_deleted(self, event):
		if not event.is_directory:
			print(f'{event.src_path} was deleted.')

	def start_program(self, filepath):
		print(f'Start Programm for: {filepath}')
		
		if filepath.find('.jpg')>0 or filepath.find('.png')>0 or filepath.find('.bmp')>0:
			os.system('tesseract "' + filepath + '" ' '/tmp/out -l deu')
			print('tesseract "' + filepath + '" ' + '/tmp/out -l deu')
			outfile= '/tmp/out.txt'
		else:
			outfile=filepath
			
		try:
			lines=""
			with open(outfile, 'r', encoding='utf-8') as datei:
				for zeile in datei:
					lines = lines + zeile
			datei.close()
			print(lines)

			lines =  re.sub(r'(\d+,\d+)\s+(\d+,\d+)', r'\1 und \2', lines)
			lines = re.sub(r'(?<=\d) (?=\d)', '', lines)

			lines = add_commas_to_digits(lines)

			text = ''
			for line in lines:
				if not line:
					continue
				text=text + line
				
			print(text)

			if text!="":
				say.raw(text)
				os.remove(filepath)
		except:
			try:
				os.remove(filepath)
			except:
				pass
			print('Error: I do nothing')

def add_commas_to_digits(text):
	def replace_digit(match):
		digit = match.group()
		if len(digit) > 4:
			return ". ".join(digit)
		else:
			return digit
	modified_text = re.sub(r'\d+', lambda m: replace_digit(m), text)
	return modified_text


event_handler = MyHandler()
observer = Observer()
observer.schedule(event_handler, path, recursive=False)

observer.start()
print(f'Monitoring directory: {path}')

try:
	while True:
		if my_watchdog.check_twice_started():
			quit()
		time.sleep(2)
except KeyboardInterrupt:
	observer.stop()
observer.join()
