# sourcebox
python/opengl implementation of interloper's sourcebox. To run the program, you need a python >3.9 install, in console you need to run the command `pip install -r requirements.txt`, then double click the main.py file.

# fork notes (READ THIS BEFORE OPENING ISSUES OR COMPLAINING)
- this is optimized for the grid view to run at 30fps, i hope you like 30fps or don't mind whatever issues occur at higher framerates that i am probably not gonna fix
- you can configure a few things in main.py (see line 20)
- BY DEFAULT the window will not flash when the "CONNECTING" text is flashing, you can re-enable the flashing by editing `main.py` and setting `disable_flashing` in `options` to `False`
- you need DejaVu Sans installed, i don't know what would happen if it's not installed
- i have only tested this on a 1920x1080 display lol
- keybinds:
  - `O` - play friend_join sound
  - `P` - manually toggle pull
  - `J` - manually change tracked object position
  - `K` - toggle whether the tracked object can change position
  - `L` - toggle random pulls
  - `M` - mute/unmute music
  - keybinds that toggle stuff output to console to tell you the new value of the thing that was toggled

# Customization (from original repo)
## you need a python install to do these changes
if you want to change the color(s) of the grid texture, go into `gridmaker.py` and edit the colors in the `power_styles` list.
you can also change the image entirely by replacing it with your own, just make sure it has the file name `grid.png`, same goes for any other texture. (remember to actualy run the .py file)

# Changelog
* v1.2a - this fork
  * font replaced with DejaVu Sans
  * abused a bunch of different whitespace characters to replicate the weird spacing of letters and numbers
  * window is now 1024x1024 when in grid view
  * window re-centers whenever it changes size between 1600x900 and 1024x1024
  * in the main menu:
    * changed how the cube rotates when activated
    * cube now plays sound anytime it's clicked
    * cone now blinks on click
    * attempted to make the hitboxes of the buttons a bit more accurate
  * in the grid view:
    * replaced the missing texture overlay with one that looks a bit more accurate
    * cyan cone is now interactive, plays sound on hover, blinks on click and sends you to the main menu afterwards
    * camera now orbits tracked object
    * tracked object now moves more accurately to what was shown in the sourcebox vod
    * background objects now have a 50% chance to spawn as 'fallers' (objects that fall indefinitely)
    * increased number of blue boxes and background objects (floaters/fallers)
    * background objects (floaters/fallers) now only have a 1 in 3 chance to regen whenever the tracked object's position changes
    * background objects (floaters/fallers) now have xyz axis lines that SHOULD scale based on distance from the camera
    * added pull mode which toggles randomly or by pressing `P`
    * red cone above tracked object is now above it in 3d space
    * blue line from tracked object now only appears sometimes and is darker (idk what's up with it it's barely visible in the vod send help)
  * ... honestly i can't be bothered to finish the rest of this changelog ok bye
* v1.2 - original repo
  * added that fuckass cyan cone
  * fixed an issue where text appeared offscreen if monitor was not 1920x1080, should work now for all resolutions
* v1.1
  * made grid look better
  * fixed some bugs
  * added more lore-accurate interactions
  * added floaters and camera focus
* v1.0
  * initial release

