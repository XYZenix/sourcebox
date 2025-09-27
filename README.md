# sourcebox
python/opengl implementation of interloper's sourcebox. To run the program, you need a python >3.9 install, in console you need to run the command `pip install -r requirements.txt`, then double click the main.py file.

# Customization
## you need a python install to do these changes
if you want to change the color(s) of the grid texture, go into `gridmaker.py` and edit the colors in the `power_styles` list.
you can also change the image entirely by replacing it with your own, just make sure it has the file name `grid.png`, same goes for any other texture. (remember to actualy run the .py file)

# Changelog
* v1.2 - CURRENT
  * added that fuckass cyan cone
  * fixed an issue where text appeared offscreen if monitor was not 1920x1080, should work now for all resolutions
* v1.1
  * made grid look better
  * fixed some bugs
  * added more lore-accurate interactions
  * added floaters and camera focus
* v1.0
  * initial release

