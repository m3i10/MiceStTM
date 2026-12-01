#!/usr/bin/env python3

import tkinter as tk
from PIL import Image, ImageTk, ImageOps
import pyscreenshot
import argparse

def parse_arguments():
	parser = argparse.ArgumentParser(description='Screenshot Viewer')
	parser.add_argument('--width', type=int, help='Width of the window in pixels', default=100)
	parser.add_argument('--height', type=int, help='Height of the window in pixels', default=100)
	parser.add_argument('--topmost', action='store_true', help='Keep window always on top', default=False)
	parser.add_argument('--mouse_cursor', action='store_true', help='Enable mouse cursor', default=False)
	
	parser.add_argument('--cursor_text', type=str, help='Text for the mouse cursor', default='⬤')
	parser.add_argument('--cursor_size', type=int, help='Size of the mouse cursor text', default=10)
	parser.add_argument('--cursor_bg_color', type=str, help='Background color of the mouse cursor', default='black')
	parser.add_argument('--cursor_fg_color', type=str, help='Text color of the mouse cursor', default='red')
	
	parser.add_argument('--window_with_mouse', action='store_true', help='Move window with mouse', default=False)
	parser.add_argument('--window_mouse_x', type=int, help='Mouse window movement x position', default=-50)
	parser.add_argument('--window_mouse_y', type=int, help='Mouse window movement y position', default=50)

	parser.add_argument('--x', type=int, help='Window x position at startup', default=100)
	parser.add_argument('--y', type=int, help='Window y position at startup', default=100)
	
	return parser.parse_args()


args = parse_arguments()

root = tk.Tk()
root.title("Screenshot Viewer")
root.geometry(f'{args.x}x{args.y}+{args.width}+{args.height}') 
root.overrideredirect(True)
if args.topmost:
	root.attributes('-topmost', True)

label = tk.Label(root)
label.pack()

if args.mouse_cursor:
	mouse_cursor = tk.Label(root, text=args.cursor_text, font=("Arial", args.cursor_size), bg=args.cursor_bg_color, fg=args.cursor_fg_color)
	mouse_cursor.place(relx=0.5, rely=0.5, anchor="center")

def take_screenshot():

	x, y = root.winfo_pointerxy()	
	if args.window_with_mouse==True:
		root.geometry(f'{args.width}x{args.height}+{x+args.window_mouse_x}+{y+args.window_mouse_y}')

	area_size = (root.winfo_width(), root.winfo_height())
	
	x = x - (area_size[0] // 2)
	y = y - (area_size[1] // 2)
	bbox = (x, y, x + area_size[0], y + area_size[1])
	
	img = pyscreenshot.grab(bbox=bbox, childprocess=False)
	
	img_inverted = ImageOps.invert(img)
	
	img_tk = ImageTk.PhotoImage(img_inverted)
	
	label.config(image=img_tk)
	label.image = img_tk

def update_screenshot():
	take_screenshot()
	root.after(10, update_screenshot)

def close_program(event):
	root.destroy()

root.bind('<Escape>', close_program)

update_screenshot()

root.mainloop()
