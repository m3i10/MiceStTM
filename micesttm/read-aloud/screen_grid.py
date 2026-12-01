#!/usr/bin/env python3
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk, Gdk, GObject
import pyautogui
import time
import cairo # cairo importiere

max_events = 7  # max clicks
fontsize=100
class TransparentGrid(Gtk.Window):
	def __init__(self):
		Gtk.Window.__init__(self, title="screen grid")

		self.set_decorated(False)
		self.set_keep_above(True)
		self.set_accept_focus(True)
		self.grab_focus()

		screen = self.get_screen()
		visual = screen.get_rgba_visual()
		if visual and screen.is_composited():
			self.set_visual(visual)
		else:
			print("Transparency is not supported!")

		  # Set up CSS for transparency

		css_provider = Gtk.CssProvider()
		css_provider.load_from_data(b"""
			window {
				background-color: rgba(0, 0, 0, 0);
			}
		""")
		
		self.get_style_context().add_provider(css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)

		self.screen_width, self.screen_height = pyautogui.size()
		self.set_default_size(self.screen_width, self.screen_height)
		self.fullscreen()

		self.drawing_area = Gtk.DrawingArea()
		self.drawing_area.connect("draw", self.on_draw)
		self.add(self.drawing_area)

		self.connect("key-press-event", self.on_key_press)

		self.grid_size = 2 
		self.grid_cells = [] 
		self.click_count = 0
		self.clicked_cell = None 
		self.draw_grid()
		
	
	def draw_grid(self):
		self.grid_cells = []
		self.mid_points = []
		cell_width = self.screen_width // self.grid_size
		cell_height = self.screen_height // self.grid_size

		for i in range(self.grid_size):
			for j in range(self.grid_size):
				cell_x = j * cell_width
				cell_y = i * cell_height
				cell_number = f"{i * self.grid_size + j + 1}"
				self.grid_cells.append((cell_x, cell_y, cell_width, cell_height, cell_number))
				
				mid_x = cell_x + cell_width // 2
				mid_y = cell_y + cell_height // 2
				self.mid_points.append((mid_x, mid_y))

		self.drawing_area.queue_draw()

	def on_draw(self, widget, cr):
		global fontsize
		
		cr.select_font_face("Arial", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_NORMAL)
		cr.set_font_size(fontsize)

		if self.clicked_cell:
			fontsize=fontsize-30
			if fontsize<8:
				fontsize=8
			

			cr.set_source_rgb(1, 0, 0)
			cr.set_line_width(2)

			cell_x, cell_y, cell_width, cell_height, _ = self.clicked_cell
			cr.rectangle(cell_x, cell_y, cell_width, cell_height)
			cr.stroke()

			sub_cell_width = cell_width // 2
			sub_cell_height = cell_height // 2

			cr.set_source_rgb(1, 1, 1)
			
			cell_number = 0
			for i in range(2):
				for j in range(2):
					cell_number += 1
					sub_cell_x = cell_x + j * sub_cell_width
					sub_cell_y = cell_y + i * sub_cell_height
					cr.rectangle(sub_cell_x, sub_cell_y, sub_cell_width, sub_cell_height)
					cr.stroke()
					cr.move_to(sub_cell_x + 10, sub_cell_y + fontsize+10)
					cr.show_text(str(cell_number))
		else:
			cr.set_source_rgb(1, 1, 1)
			cr.set_line_width(1)

			for cell in self.grid_cells:
				cell_x, cell_y, cell_width, cell_height, _ = cell
				cr.rectangle(cell_x, cell_y, cell_width, cell_height)
				cr.stroke()

			for cell in self.grid_cells:
				cell_x, cell_y, _, _, cell_number = cell
				cr.move_to(cell_x + 20, cell_y + fontsize)
				cr.show_text(cell_number)

	
		
	def split_and_number(self, cell_number):
		index = cell_number - 1
		x = index // self.grid_size
		y = index // self.grid_size

		self.grid_size *= 2
		self.grid_cells.clear()
		self.mid_points = []
		self.draw_grid()

		cell_width = self.screen_width // self.grid_size
		cell_height = self.screen_height // self.grid_size

		for i in range(self.grid_size):
			for j in range(self.grid_size):
				cell_x = j * cell_width
				cell_y = i * cell_height
				cell_x1 = cell_x + cell_width
				cell_y1 = cell_y + cell_height
				if i // 2 == x and j // 2 == y:
					self.grid_cells.append((cell_x, cell_y, cell_width, cell_height, f"{(x * 2 + y) * 4 + (i % 2) * 2 + (j % 2) + 1}"))
		self.drawing_area.queue_draw()

	def on_key_press(self, widget, event):
		if event.keyval == Gdk.KEY_Escape:
			self.close()
		elif event.keyval in [Gdk.KEY_1, Gdk.KEY_2, Gdk.KEY_3, Gdk.KEY_4]:
			if self.click_count >= max_events:
				return
		   
			if self.clicked_cell:
				cell_x, cell_y, cell_width, cell_height, _ = self.clicked_cell
				if event.keyval == Gdk.KEY_1:
					self.clicked_cell = (cell_x, cell_y, cell_width // 2, cell_height // 2, "1")
					mid_x = cell_x + cell_width // 4
					mid_y = cell_y + cell_height // 4

				elif event.keyval == Gdk.KEY_2:
					self.clicked_cell = (cell_x + cell_width // 2, cell_y, cell_width // 2, cell_height // 2, "2")
					mid_x = cell_x + (3*(cell_width // 4))
					mid_y = cell_y + cell_height // 4

				elif event.keyval == Gdk.KEY_3:
					self.clicked_cell = (cell_x, cell_y + cell_height // 2, cell_width // 2, cell_height // 2, "3")
					mid_x = cell_x + cell_width // 4
					mid_y = cell_y + (3*(cell_height // 4))

				elif event.keyval == Gdk.KEY_4:
					self.clicked_cell = (cell_x + cell_width // 2, cell_y + cell_height // 2, cell_width // 2, cell_height // 2, "4")
					mid_x = cell_x + (3*(cell_width // 4))
					mid_y = cell_y + (3*(cell_height // 4))

				self.split_and_number(int(self.clicked_cell[4]))
				self.click_count += 1
			else:
				if self.grid_cells:
					cell_width = self.screen_width
					cell_height = self.screen_height
					if event.keyval == Gdk.KEY_1:
						self.clicked_cell = self.grid_cells[0]
						mid_x = cell_width // 4
						mid_y = cell_height // 4

					elif event.keyval == Gdk.KEY_2:
						self.clicked_cell = self.grid_cells[1]
						mid_x = (3*(cell_width // 4))
						mid_y = cell_height // 4

					elif event.keyval == Gdk.KEY_3:
						self.clicked_cell = self.grid_cells[2]
						mid_x = cell_width // 4
						mid_y = (3*(cell_height // 4))

					elif event.keyval == Gdk.KEY_4:
						self.clicked_cell = self.grid_cells[3]
						mid_x = (3*(cell_width // 4))
						mid_y = (3*(cell_height // 4))
 
					self.split_and_number(int(self.clicked_cell[4]))
					self.click_count += 1
			pyautogui.moveTo(mid_x, mid_y)
if __name__ == '__main__':
	window = TransparentGrid()
	window.connect("destroy", Gtk.main_quit)
	window.show_all()

	Gtk.main()
