import OpenGL.GL as gl
from OpenGL.GLUT import *
from OpenGL.GLU import *
from opengl import *
from texture import load_texture, draw_background_quad
import math
import sys
import random
import os
import locale
import numpy as np
import time
import pygame

locale.setlocale(locale.LC_ALL,"en-US")
pygame.mixer.init()
pygame.init()

options = { # configurable options
    "menu_fps": 144, # framerate in the menu
    "cone_fps": 30, # framerate in the cone and sphere screens (works best if set to 30, 60, or 120)
    "cube_size": 8192, # size of cube
    "far_plane": 4096+32, # far edge cutoff (half of the cube_size by default)
    "fog_start": 4096-8, # fog start
    "fog_end": 4096, # fog end
    "mute_music": False, # mute music by default (can toggle at runtime by pressing M)
    "music_volume": 0.1, # range 0 to 1
    "sfx_volume": 0.2, # range 0 to 1
    "disable_flashing": True, # disable connecting screen flashing (enable if you want accuracy)
}

# only change stuff below if you know what you're doing or something

# hate
sb_dir = os.path.abspath(os.path.dirname(__file__))
# fonts
fonts = {} # leave empty
font_renders = {} # leave empty

# start background music
pygame.mixer.music.load(sb_dir + '/assets/sound/sourcebox.mp3') # full music from sourcebox vod?
pygame.mixer.music.set_volume(0 if options["mute_music"] else options["music_volume"])
pygame.mixer.music.play(-1)

# window and display settings
window_size = (1600, 900)       # 16:9
cone_win_w, cone_win_h = (1024, 1024)


INTENDED = 1920
ACTUAL = pygame.display.Info().current_w
RATIO = ACTUAL/INTENDED

window_size = (int(window_size[0]*RATIO), int(window_size[1]*RATIO))

MOVESPEED = 0                  # base movement speed
MOUSESENSITIVITY = 0           # mouse sensitivity for camera control
target_fps = options["menu_fps"]                # target frame rate
frame_time = 1.0 / target_fps  # time per frame in seconds
ratio_to_sixty = target_fps/60
DEBUG = False                  # debug mode flag (broken)
CUBESIZE = options["cube_size"]
FARPLANE = options["far_plane"]
mouse_coords = (0,0)

globalvars = {
    "pull_mode": False,
    "mute_music": options["mute_music"],
    "cone_sleep_timer": 0.3,
    "blue_line": False, # blue line on tracked sphere
    "connection_buffer": random.randint(200,600),
    "allow_wobble": True,
    "allow_pulling": True,
    "allow_moving": True,
    "pull_timer": int(random.randint(1000,5000) * ratio_to_sixty),
    "cursor_in_window": False,
    "tracked_pos": [0,0,0],
    "camera_angle": 0,
    "cube_angle": 0,
    "connection_time": 0,
    "tracking_cone_timer": 0,
    "connected": False,
    "initial_positions": {},
    "linger_weights": [ # how many frames (in 30fps) the tracked sphere should stay in one place
        30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30,
        31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 31, 32, 32, 33, 34, 35, 36, 37, 38, 39,
        40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 59, 60, 61,
        100, 150, 200, 250, 300, 350, 400, 450, 500, 600
    ],
    "metal_reg": [ # texts to randomly display next to METAL_REG
        'PLAT',
        'STOPREG_DIRTY',
        'SETREG',
        'THINK',
        'WAIT',
        'CPU_POP',
        'CPU_PUSH',
        'NAN_CREG'
    ],
    "cube_active": False,
    "screen": "menu", # starting screen (valid: menu/sphere/cone)
}

texture_manager = {
    "bg_tex": None, # main bg texture
    "bg_tex_alt": None, # alt bg texture
    "overlay_tex": None, # cone overlay texture
    "pull_tex": None, # pull text
    "cursor_tex": None, # cursor texture
    "grid_tex": None, # cone mode grid texture
}

hover_manager = {
    "cube": False,
    "sphere": False,
    "cone": False,
    "exitcone": False,

    "initial": {},
    "last": 0,
    "scale": {'cube': 1.0, 'sphere': 1.0, 'cone': 1.0, 'exitcone': 1.0},
    "timer": {'cube': 0, 'sphere': 0, 'cone': 0, 'exitcone': 0},
    "prev": {'cube': False, 'sphere': False, 'cone': False, 'exitcone': False},

    "scale_min": 1.0,
    "scale_max": 1.1,
    "pop_duration": 0.06,
}

object_manager = {
    "blue_boxes": [],
    "max_blue_boxes": 40, # old: 20, new: 40
    "floaters": [],
    "max_floaters": 100, # old: 50, new: 100
}

anim_manager = {
    "exitcone_timer": -1,
    "entercone_timer": -1,
    "entercone_blink_frames": (-1,65,64,61,60,57,56,55,54,53,52,51,50),
    "exitcone_blink_frames": (72,71,68,67,64,63),
}

# --- HELPER FUNCTIONS ---
def point_in_cube(SIZE):
    HALFSIZE = SIZE/2
    x = random.uniform(-HALFSIZE, HALFSIZE)
    y = random.uniform(-HALFSIZE, HALFSIZE)
    z = random.uniform(-HALFSIZE, HALFSIZE)
    return (x, y, z)

def calculate_normals(vertices):
    normals = []
    for i in range(0, len(vertices), 3):
        v1 = vertices[i]
        v2 = vertices[i+1]
        v3 = vertices[i+2]
        
        # calculate vectors for cross product
        vec1 = [v2[0]-v1[0], v2[1]-v1[1], v2[2]-v1[2]]
        vec2 = [v3[0]-v1[0], v3[1]-v1[1], v3[2]-v1[2]]
        
        # calculate normal using cross product
        normal = [
            vec1[1]*vec2[2] - vec1[2]*vec2[1],
            vec1[2]*vec2[0] - vec1[0]*vec2[2],
            vec1[0]*vec2[1] - vec1[1]*vec2[0]
        ]
        
        # normalize the normal vector
        length = (normal[0]**2 + normal[1]**2 + normal[2]**2)**0.5
        if length != 0:
            normal = [n/length for n in normal]
        
        normals.extend([normal]*3)  # apply same normal to all vertices in triangle
    return normals
def rgb2color(r, g, b):
    return (r/255.0, g/255.0, b/255.0)

def magnitude(point1, point2):
    """Calculate the Euclidean distance between two points."""""
    return ((point1[0] - point2[0])**2 +
            (point1[1] - point2[1])**2 +
            (point1[2] - point2[2])**2)**0.5

def draw_cursor():
    global mouse_coords
    
    # save current matrices and attributes
    glMatrixMode(GL_PROJECTION)
    glPushMatrix()
    glLoadIdentity()
    viewport = glGetIntegerv(GL_VIEWPORT)
    glOrtho(0, viewport[2], viewport[3], 0, -1, 1)
    
    glMatrixMode(GL_MODELVIEW)
    glPushMatrix()
    glLoadIdentity()
    
    # save states and disable depth test for 2D drawing
    glPushAttrib(GL_ALL_ATTRIB_BITS)
    glDisable(GL_DEPTH_TEST)
    glDisable(GL_LIGHTING)
    
    # enable blending for transparency
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    
    # enable texturing
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, texture_manager["cursor_tex"])
    
    # set color to white to show texture as is
    glColor4f(1, 1, 1, 1)

    x, y = mouse_coords
    
    # draw cursor quad
    glBegin(GL_QUADS)
    # cursor_size = 32
    cursor_size = 56
    # cursor_size = 70
    glTexCoord2f(0, 0); glVertex2f(x, y)
    glTexCoord2f(1, 0); glVertex2f(x + cursor_size, y)
    glTexCoord2f(1, 1); glVertex2f(x + cursor_size, y + cursor_size)
    glTexCoord2f(0, 1); glVertex2f(x, y + cursor_size)
    glEnd()
    
    # clean up
    glBindTexture(GL_TEXTURE_2D, 0)
    glDisable(GL_TEXTURE_2D)
    
    # restore previous states
    glPopAttrib()
    
    # restore matrices
    glMatrixMode(GL_PROJECTION)
    glPopMatrix()
    glMatrixMode(GL_MODELVIEW)
    glPopMatrix()

def exit_to_menu():
    global shapen, camera_loadtime, camera_rot_offsets, camera
    globalvars["screen"] = "menu"
    anim_manager["exitcone_timer"] = -1
    globalvars["pull_mode"] = False
    shapen = False
    globalvars["connection_time"] = 0
    globalvars["connected"] = False
    globalvars["connection_buffer"] = random.randint(200,600)
    camera_loadtime = random.randint(40,240)
    gl.glEnable(GL_LIGHTING)
    camera_rot_offsets.update({'x': 0, 'y': 0, 'z': 0})
    camera.rot = [0, 0, 0]
    camera.pos = [0, 0, 0]

def play_sound(sound,volume=options["sfx_volume"]):
    sound = pygame.mixer.Sound(sb_dir + '/' + sound)
    sound.set_volume(volume)
    sound.play()

def render_pygame_text(name,size,color,text):
    global fonts, font_renders
    if not size in fonts:
        fonts[size] = pygame.font.SysFont("DejaVu Sans", size)
    font = fonts[size]
    font_renders[name] = font.render(text,True,color)

def draw_pygame_text(name,pos):
    gl.glPushMatrix()
    gl.glLoadIdentity()
    text = font_renders[name]
    text_size = (text.get_width(),text.get_height())
    gl.glWindowPos2i(pos[0],window_size[1] - text_size[1] - pos[1])
    # text_demo_image = pygame.image.frombuffer(text_demo_surface)
    gl.glDrawPixels(text_size[0],text_size[1], gl.GL_BGRA, gl.GL_UNSIGNED_BYTE,pygame.image.tostring(text,"BGRA",True))
    gl.glPopMatrix()

tracking_cone  =   Cone(position=(0.2, -0.1, -25), radius=0.3,  height=0.6, color=(1, 0, 0), rotation=[90, 0, 0])
tracked_sphere = Sphere(position=(0, -0.4, -25),   radius=0.03, color=(1, 0.7, 0.9))
cyan_cone      = Cone(position=(5, -3.5, -25), radius=0.7, height=1.4, color=(0, 1, 1), rotation=[90, -15, 30])
cyan_cone_mv = None
cyan_cone_pm = None
def draw_tracking_cone():
    globalvars["tracking_cone_timer"] += 1

    if globalvars["tracking_cone_timer"] > 40 * ratio_to_sixty:
        globalvars["tracking_cone_timer"] = 0

    if globalvars["tracking_cone_timer"] < (40*ratio_to_sixty)/2:
        # gl.glPushMatrix()
        # gl.glLoadIdentity()

        # Draw the cone
        gl.glDisable(gl.GL_BLEND)
        tracking_cone.render()
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glEnable(gl.GL_COLOR_MATERIAL)
        gl.glColorMaterial(gl.GL_FRONT_AND_BACK, gl.GL_AMBIENT_AND_DIFFUSE)
        # gl.glPopMatrix()

endpoint  = (random.uniform(-1000, 1000), random.uniform(-1000, 1000), random.uniform(-1000, 1000))
endpoint2 = (random.uniform(-1000, 1000), random.uniform(-1000, 1000), random.uniform(-1000, 1000))

basewobble = 0.0025
wobblerate = basewobble
setwobble = False
sphererunning = False
tracked_sphere_ogpos = [0,0,0]
tracked_sphere_glitchmode = False
tracked_sphere_correction_frames = 0
tracked_sphere_correction_frames_left = 0
allow_running = False
# runspeed = [random.uniform(-1, 1), random.uniform(-10, 1), random.uniform(-1, 1)]
runspeed = [0,0,0]
def draw_tracked_sphere():
    global basewobble, wobblerate, setwobble, runspeed, sphererunning, tracked_sphere_ogpos, tracked_sphere_correction_frames, tracked_sphere_correction_frames_left, tracked_sphere_glitchmode, allow_running, cyan_cone_pm, cyan_cone_mv
    # gl.glPushMatrix()
    # gl.glLoadIdentity()

    if globalvars["pull_mode"]:
        sphererunning = False
        wobblerate = basewobble
    # Draw the sphere
    tracked_sphere.position = [
        tracked_sphere.position[0] + random.uniform(-wobblerate, wobblerate) + (runspeed[0]/300 if sphererunning else 0),
        tracked_sphere.position[1] + random.uniform(-wobblerate, wobblerate) + (runspeed[1]/300 if sphererunning else 0),
        tracked_sphere.position[2] + random.uniform(-wobblerate, wobblerate) + (runspeed[2]/300 if sphererunning else 0),
    ]
    tracking_cone.position = [
        # tracked_sphere.position[0] + 0.2,  # slightly in front of the sphere
        tracked_sphere.position[0],
        # tracked_sphere.position[1] + 0.2,  # slightly above the sphere
        tracked_sphere.position[1] + 0.5,  # slightly above the sphere
        tracked_sphere.position[2]
    ]
    gl.glDisable(GL_LIGHTING)
    gl.glPushMatrix()
    gl.glLoadIdentity()
    cyan_cone_pm = gl.glGetDoublev(gl.GL_PROJECTION_MATRIX)
    cyan_cone_mv = gl.glGetDoublev(gl.GL_MODELVIEW_MATRIX)
    cyan_cone.color = (.15,.15,.15) if (anim_manager["exitcone_timer"] in anim_manager["exitcone_blink_frames"]) else (1,0,0) if (hover_manager["exitcone"] or anim_manager["exitcone_timer"] != -1) else (0,1,1)
    cyan_cone.render()
    gl.glPopMatrix()
    if random.randint(0, 100)/100 < 0.1 and setwobble == False and sphererunning == False and globalvars["allow_wobble"] and allow_running and globalvars["allow_moving"] and not globalvars["pull_mode"] and not tracked_sphere_glitchmode:
        setwobble  = True
        wobblerate = 0.01
        sphererunning = True
        runspeed = [
            random.uniform(-10, 10) * (30/options["cone_fps"]),
            random.uniform(-10, 10) * (30/options["cone_fps"]),
            random.uniform(-10, 10) * (30/options["cone_fps"])
        ]
        # runspeed = [random.uniform(-5, 5), random.uniform(-5, 5), random.uniform(-5, 5)]
        tracked_sphere_correction_frames = random.randint(10,30) * ratio_to_sixty
        tracked_sphere_glitchmode = True
        # runspeed = [random.uniform(-2, 2), random.uniform(-2, 2), random.uniform(-2, 2)]

    if tracked_sphere_correction_frames > 0:
        if tracked_sphere_correction_frames_left > 0:
            tracked_sphere_correction_frames_left -= 1
        elif (random.randint(0,50) < 5 if globalvars["pull_mode"] else random.randint(0,100) < 5):
            tracked_sphere_correction_frames = 0
            runspeed = [0,0,0]
            tracked_sphere.position = tracked_sphere_ogpos
        elif (random.randint(0,50) < 20 if globalvars["pull_mode"] else random.randint(0,100) < 10):
            runspeed = [
                runspeed[0]*0.8,
                runspeed[1]*0.8,
                runspeed[2]*0.8
            ]
            allow_running = False
        else:
            tracked_sphere_correction_frames_left = tracked_sphere_correction_frames
            tracked_sphere.position = tracked_sphere_ogpos



    if wobblerate > basewobble:
        wobblerate -= 0.001
    else:
        setwobble  = False
        wobblerate = basewobble
    tracked_sphere.render()

    gl.glEnable(gl.GL_BLEND)
    gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE)

    gl.glLineWidth(0.1)
    gl.glColor4f(1.0, 0.3, 0.3,0.75)
    gl.glBegin(gl.GL_LINES)

    #draw a line starting at the sphere and going to nowhere
    gl.glVertex3f(tracked_sphere.position[0], tracked_sphere.position[1], tracked_sphere.position[2])
    gl.glVertex3f(*endpoint)

    if globalvars["blue_line"]:
        gl.glColor4f(0.0,0.0,1.0,0.35)
        gl.glVertex3f(tracked_sphere.position[0], tracked_sphere.position[1], tracked_sphere.position[2])
        gl.glVertex3f(*endpoint2)  # vertical line to the sky
    gl.glEnd()
    gl.glEnable(GL_LIGHTING)
    # gl.glPopMatrix()

class Camera:
    def __init__(self):
        self.pos = [0,0, 0]  # in 3d
        self.rot = [0,0,0]  # (pitch, yaw, roll)
        if DEBUG:
            self.move_speed        = 20
            self.mouse_sensitivity = 0.1
        else:
            self.move_speed        = MOVESPEED
            self.mouse_sensitivity = MOUSESENSITIVITY
        self.last_mouse    = (window_size[0] / 2, window_size[1] / 2)
        self.keys_pressed  = set()  # currently pressed keys
        self.first_mouse   = True    # flag for first mouse movement
        self.window_center = (window_size[0] / 2, window_size[1] / 2)  # window center coordinates
        self.just_wrapped  = False  # flag to prevent immediate re-wrapping after first wrap

    def update(self):
        # handle continuous keyboard movement
        forward = math.sin(math.radians(self.rot[1]))  # forward direction vector
        right   = math.cos(math.radians(self.rot[1]))    # right direction vector
        
        # process movement based on pressed keys
        if b'w' in self.keys_pressed:  # move forward
            self.pos[0] -= forward * self.move_speed
            self.pos[2] -= right   * self.move_speed
        if b's' in self.keys_pressed:  # move backward
            self.pos[0] += forward * self.move_speed
            self.pos[2] += right   * self.move_speed
        if b'a' in self.keys_pressed:  # strafe left
            self.pos[0] -= right   * self.move_speed
            self.pos[2] += forward * self.move_speed
        if b'd' in self.keys_pressed:  # strafe right
            self.pos[0] += right   * self.move_speed
            self.pos[2] -= forward * self.move_speed
        if b' ' in self.keys_pressed:  # move up
            self.pos[1] += self.move_speed
        if b'z' in self.keys_pressed:  # move down
            self.pos[1] -= self.move_speed
        if b'e' in self.keys_pressed:  # log position
            print("Camera Pos")
            x, y, z = round(self.pos[0],1), round(self.pos[1],1), round(self.pos[2],1)
            print(f"X: {x}, Y: {y}, Z: {z}")

    def handle_mouse(self, x, y):
        if self.first_mouse:
            self.last_mouse = (x, y)
            self.first_mouse = False
            return
        if self.just_wrapped:
            self.last_mouse = (x, y)
            self.just_wrapped = False
            return  # skip frames movement

        # calculate mouse movement
        dx = x - self.last_mouse[0]
        dy = y - self.last_mouse[1]

        # update rotation
        self.rot[1] -= dx * self.mouse_sensitivity  # yaw (left/right)
        self.rot[0] -= dy * self.mouse_sensitivity  # pitch (up/down)
        
        # normalize yaw to stay within 0-360 degrees
        self.rot[1] = self.rot[1] % 360.0
        
        # clamp pitch to prevent over-rotation
        self.rot[0] = max(-89.0, min(89.0, self.rot[0]))

        # update last position
        self.last_mouse = (x, y)

        # handle mouse wrapping at window edges (kept for debugging)
        wrap_margin = 50  # pixels from edge to trigger wrap
        wrap_needed = False
        new_x, new_y = x, y

        if x < wrap_margin:
            new_x = self.window_center[0] * 2 - wrap_margin
            wrap_needed = True
        elif x > self.window_center[0] * 2 - wrap_margin:
            new_x = wrap_margin
            wrap_needed = True

        if y < wrap_margin:
            new_y = self.window_center[1] * 2 - wrap_margin
            wrap_needed = True
        elif y > self.window_center[1] * 2 - wrap_margin:
            new_y = wrap_margin
            wrap_needed = True
        
        #if wrap_needed:
        #    glutWarpPointer(int(new_x), int(new_y))
        #    self.last_mouse = (new_x, new_y)
        #    self.just_wrapped = True

    def apply(self):
        gl.glRotatef(-self.rot[0], 1, 0, 0)  # pitch rotation
        gl.glRotatef(-self.rot[1], 0, 1, 0)  # yaw rotation
        gl.glRotatef(-self.rot[2], 0, 0, 1)  # roll rotation
        gl.glTranslatef(-self.pos[0], -self.pos[1], -self.pos[2])

# separate offsets for each grid plane
camera = Camera()
camera_rot_offsets = {
    'x':0.0,
    'y':0.0,
    'z':0.0
}
tracker_active = True


class BlueBox:
    def __init__(self):
        self.position = point_in_cube(CUBESIZE)
        self.rotation = [0,0,0]  # random rotation on all axes
        self.x = self.position[0]
        self.y = self.position[1]
        self.z = self.position[2]
        self.size = {
            'x':random.uniform(20, 200),
            'y':random.uniform(20, 200),
            'z':random.uniform(20, 200)
        }
        self.alpha = 0.1
    
    def render(self):
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        
        gl.glPushMatrix()
        # move to position
        gl.glTranslatef(self.x, self.y, self.z)
        # apply rotation
        gl.glRotatef(self.rotation[0], 1, 0, 0)
        gl.glRotatef(self.rotation[1], 0, 1, 0)
        gl.glRotatef(self.rotation[2], 0, 0, 1)

        gl.glColor4f(0.0, 0.0, 1.0, self.alpha)  # blue color with alpha
        
        sx = self.size['x']
        sy = self.size['y']
        sz = self.size['z']

        # Half-sizes for centering
        hx, hy, hz = sx / 2, sy / 2, sz / 2

        # FRONT face (+Z)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f(-hx, -hy,  hz)
        gl.glVertex3f( hx, -hy,  hz)
        gl.glVertex3f( hx,  hy,  hz)
        gl.glVertex3f(-hx,  hy,  hz)
        gl.glEnd()

        # BACK face (-Z)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f( hx, -hy, -hz)
        gl.glVertex3f(-hx, -hy, -hz)
        gl.glVertex3f(-hx,  hy, -hz)
        gl.glVertex3f( hx,  hy, -hz)
        gl.glEnd()

        # LEFT face (-X)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f(-hx, -hy, -hz)
        gl.glVertex3f(-hx, -hy,  hz)
        gl.glVertex3f(-hx,  hy,  hz)
        gl.glVertex3f(-hx,  hy, -hz)
        gl.glEnd()

        # RIGHT face (+X)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f( hx, -hy,  hz)
        gl.glVertex3f( hx, -hy, -hz)
        gl.glVertex3f( hx,  hy, -hz)
        gl.glVertex3f( hx,  hy,  hz)
        gl.glEnd()

        # TOP face (+Y)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f(-hx,  hy,  hz)
        gl.glVertex3f( hx,  hy,  hz)
        gl.glVertex3f( hx,  hy, -hz)
        gl.glVertex3f(-hx,  hy, -hz)
        gl.glEnd()

        # BOTTOM face (-Y)
        gl.glBegin(gl.GL_QUADS)
        gl.glVertex3f(-hx, -hy, -hz)
        gl.glVertex3f( hx, -hy, -hz)
        gl.glVertex3f( hx, -hy,  hz)
        gl.glVertex3f(-hx, -hy,  hz)
        gl.glEnd()
        
        gl.glPopMatrix()
        gl.glDisable(gl.GL_BLEND)

class Floater:
    def __init__(self):
        self.pos          = point_in_cube(CUBESIZE)
        self.original_pos = self.pos
        self.baseradius   = random.uniform(5, 20)
        self.object       = Sphere(self.pos, self.baseradius, (1, 0.7, 0.9))
        self.is_faller    = random.random() > 0.5
        self.fall_vel     = 0.5
        self.run_x        = 0 if self.is_faller else random.randint(-10, 10)
        self.run_y        = 0 if self.is_faller else random.randint(-10, 10)
        self.run_z        = 0 if self.is_faller else random.randint(-10, 10)
        self.lifetime     = 10
        self.running      = False
    def update(self):
        if self.running:
            self.pos = (
                self.pos[0] + self.run_x,
                self.pos[1] + self.run_y,
                self.pos[2] + self.run_z
            )
            self.object.position = self.pos
        else:
            if random.random() < 0.01:
                self.running = True
        distance = magnitude(camera.pos, self.pos)
        self.object.size = self.baseradius * (distance/CUBESIZE)
        axis_line_width = 5 * (self.baseradius * (distance/CUBESIZE))
        if self.is_faller:
            self.fall_vel = min(self.fall_vel * 2, 10)
            self.run_y = -self.fall_vel
        if not self.is_faller:
            gl.glLineWidth(0.1)
            gl.glColor4f(1.0, 0.3, 0.3, 0.5)
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
            draw_line(
                self.original_pos,
                self.pos
            )
            gl.glDisable(gl.GL_BLEND)
        # x
        gl.glLineWidth(0.1)
        gl.glColor4f(0.0, 1.0, 0.0, 1.0)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        draw_line(
            self.pos,
            (self.pos[0] + axis_line_width, self.pos[1], self.pos[2])
        )
        gl.glDisable(gl.GL_BLEND)
        # y
        gl.glLineWidth(0.1)
        gl.glColor4f(0.0, 0.0, 1.0, 1.0)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        draw_line(
            self.pos,
            (self.pos[0], self.pos[1] + axis_line_width, self.pos[2])
        )
        gl.glDisable(gl.GL_BLEND)
        # z
        gl.glLineWidth(0.1)
        gl.glColor4f(1.0, 0.0, 0.0, 1.0)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        draw_line(
            self.pos,
            (self.pos[0], self.pos[1], self.pos[2] + axis_line_width)
        )
        gl.glDisable(gl.GL_BLEND)
def update_factor(value,force=False):
    global tracked_sphere, camera, endpoint, wobblerate, setwobble, basewobble, endpoint2, camera_rot_offsets, tracking_cone, sphererunning, tracked_sphere_glitchmode, tracked_sphere_ogpos, allow_running
    offsetcap = CUBESIZE/2
    # offsetcap = CUBESIZE/1.5 if random.random() > .5 else CUBESIZE/2
    if not allow_running and globalvars["connected"]:
        wobblerate = basewobble
        setwobble = False
        allow_running = random.random() > 0.9
    if random.random() > 0.8:
        tracked_sphere_glitchmode = False
    if (globalvars["allow_moving"] and not globalvars["pull_mode"]) or force:
        globalvars["tracked_pos"] = [
            0 + random.uniform(-offsetcap, offsetcap),
            0 + random.uniform(-offsetcap, offsetcap),
            0 + random.uniform(-offsetcap, offsetcap)
        ]
        globalvars["blue_line"] = True if random.randint(0,2) == 1 else False
        update_coordinates()
    if (globalvars["screen"] == "cone" and globalvars["allow_moving"] and not globalvars["pull_mode"]) or force:
        if not DEBUG:
            if random.random() < 0.33:
                regen_floaters()
            if random.random() > 0.8:
                sphererunning = False
            camera_rot_offsets.update({
                'x': 0,
                'y': 0,
                'z': 0,
            })
            tracked_sphere.pos = globalvars["tracked_pos"]
            camera.pos = globalvars["tracked_pos"]
            camera.pos[0] += math.cos(globalvars["camera_angle"]*math.pi/180)
            camera.pos[2] += math.sin(globalvars["camera_angle"]*math.pi/180)
            tracking_cone.rotation = [90, 0, 0]
        # tracked_sphere.position = (0.2, -0.1, -25)
        tracked_sphere.position = globalvars["tracked_pos"]
        tracked_sphere_ogpos = [
            tracked_sphere.position[0],
            tracked_sphere.position[1],
            tracked_sphere.position[2],
        ]
        endpoint  = (random.uniform(-1000, 1000), random.uniform(-1000, 1000), random.uniform(-1000, 1000))
        endpoint2 = (random.uniform(-1000, 1000), random.uniform(-1000, 1000), random.uniform(-1000, 1000))
    if not force:
        glutTimerFunc(800 if not globalvars["connected"] else int(globalvars["linger_weights"][random.randint(0, len(globalvars["linger_weights"])-1)] * 30), update_factor, 0)

def draw_grid():
    global metal_reg_display_2, MOVESPEED, MOUSESENSITIVITY, CUBESIZE
    MOVESPEED        = 5
    MOUSESENSITIVITY = 0.1
    # enable blending for transparency
    camera.rot = [
        # camera.rot[0] + camera_rot_offsets['x'],
        # camera.rot[1] + camera_rot_offsets['y'],
        # camera.rot[2] + camera_rot_offsets['z']
        # math.cos((camera.rot[1]-180)/36)*24,
        # camera.rot[1] + camera_rot_offsets['x'],
        0,
        90 - globalvars["camera_angle"],
        20
    ]
    gl.glEnable(gl.GL_BLEND)
    gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

    
    if random.randint(0,2) == 2:
        metalreg_text = globalvars["metal_reg"][random.randint(0, len(globalvars["metal_reg"])-1)]
        render_pygame_text("metalreg2",24,clr_orange,metalreg_text)

    def render_grid_3d():
        gl.glEnable(gl.GL_LIGHTING)
        gl.glDisable(gl.GL_LIGHTING)
        size              = CUBESIZE
        halfsize          = size/2
        GridCube.size     = size
        GridCube.position = [-halfsize, -halfsize, -halfsize]
        quads = [
            Quad((-halfsize, -halfsize       , -0.01    ), size, rotation=[0, 0, 0] , textureid=texture_manager["grid_tex"]),      # front face (XY)
            Quad((-halfsize, -(size+0.01)    , -halfsize), size, rotation=[90, 0, 0], textureid=texture_manager["grid_tex"]),     # XZ
            Quad((-0.01    , -halfsize       , -halfsize), size, rotation=[0, 90, 0], textureid=texture_manager["grid_tex"]),     # YZ
        ]
        gl.glEnable(gl.GL_DEPTH_TEST)
        
        for quad in quads:
            quad.render()
        GridCube.render()
        gl.glEnable(gl.GL_DEPTH_TEST)

    render_grid_3d()
    gl.glEnable(gl.GL_LIGHTING)

def init():
    global last_frame_time, cone_win_w, cone_win_h, winter
    
    # initialize frame timing
    last_frame_time = time.time()
    
    # load both background textures and get dimensions
    texture_manager["bg_tex"], _, _     = load_texture(sb_dir + '/assets/img/checkerboard.png')
    texture_manager["bg_tex_alt"], _, _ = load_texture(sb_dir + '/assets/img/checkerboardmissing.png')
    texture_manager["overlay_tex"], _, _        = load_texture(sb_dir + '/assets/img/missing_ball.png')
    texture_manager["grid_tex"], _, _           = load_texture(sb_dir + '/assets/img/grid_winter.png' if winter else sb_dir + '/assets/img/grid_dark.png')
    texture_manager["cursor_tex"], _, _         = load_texture(sb_dir + '/assets/img/cursor.png')
    texture_manager["pull_tex"], _, _         = load_texture(sb_dir + '/assets/img/pull_sq.png')

    # store initial positions
    globalvars["initial_positions"]['cube'] = list(ButtonCube.position)
    GridCube.textureid = texture_manager["grid_tex"]
    # enable rendering features
    gl.glEnable(gl.GL_DEPTH_TEST)
    gl.glEnable(gl.GL_LINE_SMOOTH)
    gl.glEnable(gl.GL_BLEND)
    gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
    
    # enable lighting
    gl.glEnable(gl.GL_LIGHTING)
    gl.glEnable(gl.GL_LIGHT0)
    gl.glEnable(gl.GL_COLOR_MATERIAL)
    gl.glColorMaterial(gl.GL_FRONT_AND_BACK, gl.GL_AMBIENT_AND_DIFFUSE)
    
    # set up light properties
    gl.glLight(gl.GL_LIGHT0, gl.GL_POSITION, (0.0, 0.0, -100.0, 1.0))
    gl.glLight(gl.GL_LIGHT0, gl.GL_AMBIENT,  (0.0, 0.0, 0.0, 1.0))
    gl.glLight(gl.GL_LIGHT0, gl.GL_DIFFUSE,  (0.6, 0.6, 0.6, 1.0))
    gl.glLight(gl.GL_LIGHT0, gl.GL_SPECULAR, (1.0, 1.0, 1.0, 1.0))
    
    # set up material properties
    gl.glMaterial(gl.GL_FRONT_AND_BACK, gl.GL_SPECULAR, (0.0, 0.0, 0.0, 1.0))
    gl.glMaterial(gl.GL_FRONT_AND_BACK, gl.GL_SHININESS, 0.0)



ButtonCube   =   Cube(position=(-1.3,-0.5,-9),    size=1.25,             color=(0.5,0.5,0.5), rotation=[15, -25, -21])
GridCube     =   Cube(position=(-1.3,2,-9),       size=1.25,             color=(1,0,0),       rotation=[0,0,0])
ButtonSphere = Sphere(position=(0.7,-0.2,-8.5),   radius=0.85,           color=(0.5,0.5,0.5))
ButtonCone   =   Cone(position=(6,-3.5,-10),      radius=.5,   height=1, color=(0.5,0.5,0.5), rotation=[-120,23,-35])

def check_hover(x, y):
    # get ray from mouse position
    ray_origin, ray_dir = get_ray_from_mouse(x, y, cyan_cone_mv, cyan_cone_pm)

    if globalvars["screen"] == "menu" and not (-1 < anim_manager["entercone_timer"] < 63):
        # check cube
        cube_pos   = ButtonCube.position
        cube_size  = 1.25
        box_min    = np.array([cube_pos[0], cube_pos[1], cube_pos[2]])
        box_max    = np.array([cube_pos[0] + cube_size, cube_pos[1] + cube_size, cube_pos[2] + cube_size])
        hover_manager["cube"] = aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max)
        
        # check sphere
        sphere_pos    = ButtonSphere.position
        sphere_radius = 0.85
        # sphere_pos    = (ButtonSphere.position[0] - .3, ButtonSphere.position[1] - .5, ButtonSphere.position[2])
        # sphere_radius = 1
        box_min       = np.array([sphere_pos[0] - sphere_radius/1.25, sphere_pos[1] - sphere_radius/1.25, sphere_pos[2] - sphere_radius/1.25])
        box_max       = np.array([sphere_pos[0] + sphere_radius/1.25, sphere_pos[1] + sphere_radius/1.25, sphere_pos[2] + sphere_radius/1.25])
        hover_manager["sphere"]  = aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max)
        
        # check cone
        cone_pos    = ButtonCone.position
        cone_radius = 0.5
        cone_height = 1
        box_min     = np.array([cone_pos[0] - cone_radius/1.5, cone_pos[1], cone_pos[2] - cone_radius/1.5])
        box_max     = np.array([cone_pos[0] + cone_radius/1.5, cone_pos[1] + cone_height, cone_pos[2] + cone_radius/1.5])
        hover_manager["cone"] = aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max)
    elif globalvars["screen"] == "cone":
        # check exit cone
        exitcone_pos    = cyan_cone.position
        exitcone_radius = 0.7
        exitcone_height = 1.4
        box_min         = np.array([exitcone_pos[0], exitcone_pos[1], exitcone_pos[2]])
        box_max         = np.array([exitcone_pos[0] + exitcone_radius, exitcone_pos[1] + exitcone_height, exitcone_pos[2] + exitcone_radius])
        hover_manager["exitcone"] = aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max)

def motion_func(x, y):
    global mouse_coords, DEBUG
    mouse_coords = (x,y)
    if globalvars["screen"] != "sphere":
        camera.handle_mouse(x, y)
        check_hover(x, y)

def update_hover_animations():
    current_time = glutGet(GLUT_ELAPSED_TIME)
    delta_time = (current_time - hover_manager["last"]) / 1000.0  # convert to seconds
    hover_manager["last"] = current_time
    
    # update cube animation
    if hover_manager["cube"] != hover_manager["prev"]['cube']:  # hover state changed
        if hover_manager["cube"] and globalvars["screen"] == "menu":  # just started hovering
            # play click sound
            play_sound('assets/sound/click.wav')
            hover_manager["timer"]['cube'] = 0  # reset timer
            hover_manager["scale"]['cube'] = hover_manager["scale_max"]  # start at max scale
        hover_manager["prev"]['cube'] = hover_manager["cube"]
    
    if hover_manager["cube"] and not globalvars["cube_active"]:
        hover_manager["timer"]['cube'] += delta_time
        # smoothly return to normal scale over the duration
        progress = min(1.0, hover_manager["timer"]['cube'] / hover_manager["pop_duration"])
        hover_manager["scale"]['cube'] = hover_manager["scale_max"] + (hover_manager["scale_min"] - hover_manager["scale_max"]) * progress
    else:
        hover_manager["scale"]['cube'] = hover_manager["scale_min"]
    
    # update sphere animation
    if hover_manager["sphere"] != hover_manager["prev"]['sphere']:
        if hover_manager["sphere"] and globalvars["screen"] == "menu":
            play_sound('assets/sound/click.wav')
            hover_manager["timer"]['sphere'] = 0
            hover_manager["scale"]['sphere'] = hover_manager["scale_max"]
        hover_manager["prev"]['sphere'] = hover_manager["sphere"]
    
    if hover_manager["sphere"]:
        hover_manager["timer"]['sphere'] += delta_time
        progress = min(1.0, hover_manager["timer"]['sphere'] / hover_manager["pop_duration"])
        hover_manager["scale"]['sphere'] = hover_manager["scale_max"] + (hover_manager["scale_min"] - hover_manager["scale_max"]) * progress
    else:
        hover_manager["scale"]['sphere'] = hover_manager["scale_min"]
    
    # update cone animation
    if hover_manager["cone"] != hover_manager["prev"]['cone']:
        if hover_manager["cone"] and globalvars["screen"] == "menu":
            play_sound('assets/sound/click.wav')
            hover_manager["timer"]['cone'] = 0
            hover_manager["scale"]['cone'] = hover_manager["scale_max"]
        hover_manager["prev"]['cone'] = hover_manager["cone"]
    
    if hover_manager["cone"]:
        hover_manager["timer"]['cone'] += delta_time
        progress = min(1.0, hover_manager["timer"]['cone'] / hover_manager["pop_duration"])
        hover_manager["scale"]['cone'] = hover_manager["scale_max"] + (hover_manager["scale_min"] - hover_manager["scale_max"]) * progress
    else:
        hover_manager["scale"]['cone'] = hover_manager["scale_min"]

    # update cone animation
    if hover_manager["exitcone"] != hover_manager["prev"]['exitcone']:
        if hover_manager["exitcone"] and globalvars["screen"] == "cone":
            play_sound('assets/sound/click.wav')
            hover_manager["timer"]['exitcone'] = 0
            hover_manager["scale"]['exitcone'] = hover_manager["scale_max"]
        hover_manager["prev"]['exitcone'] = hover_manager["exitcone"]
    
    if hover_manager["exitcone"]:
        hover_manager["timer"]['exitcone'] += delta_time
        progress = min(1.0, hover_manager["timer"]['exitcone'] / hover_manager["pop_duration"])

graphicsdriver = Text2D(position=(window_size[0]/2,window_size[1]/2,0), text="WARNING: NO GRAPHICS DRIVER DETECTED PLEASE ENABLE A VALID GRAPHICS DRIVER", color=(1,0,0), scale=2.0, center=True, font=GLUT_STROKE_ROMAN) # type: ignore

def generate_coords():
    global CUBESIZE
    coords = []
    # for i in range(3):
    for pos in globalvars["tracked_pos"]:
        coords.append("   ".join(locale.localize(str(round((pos if pos >= 0 else pos * -1)*(100000000/(CUBESIZE/2)),3)),grouping=True)).replace(","," , ").replace("."," . "))
    
    return coords

headeryellow = rgb2color(204, 195, 50)
lightyellow  = rgb2color(224, 201, 94)
burntorange  = rgb2color(197, 92 , 43)
displayred   = rgb2color(185, 6  , 30)

clr_yellow = (224, 201, 94)
clr_orange = (197, 92, 43)
clr_red    = (185, 6, 30)

winter = False
if winter: # winter
    clr_yellow = (90, 220, 243)
    clr_orange = (71, 120, 165)
    clr_red    = (54, 81, 255)

scale_ratio = 1.8
line_height = 35
starting_y = 30
ycoord_for_locat = starting_y
ycoord_for_valid = starting_y+(line_height*1)
ycoord_for_xdisp = starting_y-2+(line_height*2)
ycoord_for_ydisp = starting_y-2+(line_height*3)
ycoord_for_zdisp = starting_y-2+(line_height*4)
ycoord_for_xcord = starting_y+(line_height*2)
ycoord_for_ycord = starting_y+(line_height*3)
ycoord_for_zcord = starting_y+(line_height*4)
ycoord_for_metal = starting_y+(line_height*5)

x_display           = Text2D(position=(60,  (window_size[1]-ycoord_for_xdisp+6)/RATIO, 0), text="X",                                                                                color=lightyellow , scale=2.0*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
y_display           = Text2D(position=(60-10,  (window_size[1]-ycoord_for_ydisp+6)/RATIO, 0), text="Y",                                                                                color=lightyellow , scale=2.0*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
z_display           = Text2D(position=(60-14,  (window_size[1]-ycoord_for_zdisp+6)/RATIO, 0), text="Z",                                                                                color=lightyellow , scale=2.0*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
xcoord_display      = Text2D(position=(100,  (window_size[1]-ycoord_for_xcord)/RATIO, 0), text="0",                                                                                  color=displayred  , scale=2.5*scale_ratio, thickness=3.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
ycoord_display      = Text2D(position=(100-10,  (window_size[1]-ycoord_for_ycord)/RATIO, 0), text="0",                                                                                  color=displayred  , scale=2.5*scale_ratio, thickness=3.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
zcoord_display      = Text2D(position=(100-14,  (window_size[1]-ycoord_for_zcord)/RATIO, 0), text="0",                                                                                  color=displayred  , scale=2.5*scale_ratio, thickness=3.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
connecting_display  = Text2D(position=(-26,   window_size[1]/2   /RATIO, 0), text="NG CONNECTION...",                                                                  color=displayred  , scale=2.0*scale_ratio, thickness=3.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
location_display    = Text2D(position=(32,  (window_size[1]-ycoord_for_locat)/RATIO, 0), text="LOCATED WFA3Y-A [INTERLOPE.DME]",                                                    color=headeryellow, scale=2.1*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
validator_display   = Text2D(position=(32,  (window_size[1]-ycoord_for_valid)/RATIO, 0), text="VALIDATORS HAVE NOT BEEN VERIFIED, PLEASE CONTACT YOUR SUPERVISOR FOR INSTRUCTIONS", color=lightyellow , scale=2.1*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_MONO_ROMAN) # type: ignore
metal_reg_display   = Text2D(position=(32,  (window_size[1]-ycoord_for_metal)/RATIO, 0), text="METAL_REG-",                                                                         color=lightyellow , scale=2.1*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_ROMAN) # type: ignore
metal_reg_display_2 = Text2D(position=(355, (window_size[1]-(ycoord_for_metal-3))/RATIO, 0), text="NONE",                                                                               color=burntorange , scale=1.6*scale_ratio, thickness=2.0*RATIO, font=GLUT_STROKE_ROMAN) # type: ignore

def update_coordinates():
    xtext, ytext, ztext = generate_coords()
    render_pygame_text("x2",38,clr_red,xtext)
    render_pygame_text("y2",38,clr_red,ytext)
    render_pygame_text("z2",38,clr_red,ztext)

if len(object_manager["blue_boxes"]) < object_manager["max_blue_boxes"]:
    while len(object_manager["blue_boxes"]) < object_manager["max_blue_boxes"]:
        object_manager["blue_boxes"].append(BlueBox())

def regen_floaters():
    for floater in object_manager["floaters"]:
        object_manager["floaters"].remove(floater)
    while len(object_manager["floaters"]) < object_manager["max_floaters"]:
        object_manager["floaters"].append(Floater())

shapen = False
is_window_coned = False
ping_cooldown = random.randint(1000,2000) * 0.5
camera_loadtime = random.randint(40,240)

# render fonts
if winter:
    render_pygame_text("located",32,clr_yellow,"L O C A T E D    D M 2 2 5 - A    [  W I N T E R .  D M E ]")
else:
    render_pygame_text("located",32,clr_yellow,"L O C A T E D    W F A 3 Y - A    [  I N T E R L O P E .  D M E ]")
render_pygame_text("validators",30,clr_yellow,"V A L I D A T O R S    H A V E    N O T    B E E N    V E R I F I E D ,    P L E A S E")
render_pygame_text("x",32,clr_yellow,"X")
render_pygame_text("y",32,clr_yellow,"Y")
render_pygame_text("z",32,clr_yellow,"Z")
render_pygame_text("metalreg",31,clr_yellow,"METAL_REG-")
render_pygame_text("x2",38,clr_red," ")
render_pygame_text("y2",38,clr_red," ")
render_pygame_text("z2",38,clr_red," ")
render_pygame_text("metalreg2",24,clr_orange," ")
render_pygame_text("connecting",31,clr_red,"NG CONNECTION...")
render_pygame_text("driver_error",28,(255,0,0),"WARNING: NO GRAPHICS DRIVER DETECTED PLEASE ENABLE A VALID GRAPHICS DRIVER")


def display():
    global last_frame_time, shapen, is_window_coned, window_size, cone_win_w, cone_win_h, target_fps, frame_time, ratio_to_sixty, ping_cooldown, camera_loadtime
    if globalvars["screen"] == "cone":
        globalvars["camera_angle"] += (0.1 / ratio_to_sixty) if (globalvars["connection_time"] < (camera_loadtime * ratio_to_sixty)) else (0.025 / ratio_to_sixty)
        globalvars["camera_angle"] = globalvars["camera_angle"] % 360
        
        # if globalvars["connection_time"] in (20, 70):
        #     play_sound('assets/sound/friend_join.wav')

        camera.pos = [
            globalvars["tracked_pos"][0] + (math.cos((globalvars["camera_angle"]*math.pi)/180)*25),
            globalvars["tracked_pos"][1] + (math.cos((globalvars["camera_angle"]*math.pi)/180)*9),
            globalvars["tracked_pos"][2] + (math.sin((globalvars["camera_angle"]*math.pi)/180)*25),
        ]
        camera.update()
        camera.apply()
        if ping_cooldown < 1:
            if random.random() > 0.9 and (globalvars["connection_time"] < (camera_loadtime * ratio_to_sixty)):
                play_sound('assets/sound/friend_join.wav')
                ping_cooldown = (random.randint(1000,2000) * 0.5) * random.randint(4,7) # stop it from replaying too soon
            else:
                ping_cooldown = random.randint(1000,2000) * 0.5
        else:
            ping_cooldown -= 1

    if anim_manager["exitcone_timer"] == 0:
        exit_to_menu()
    if anim_manager["entercone_timer"] == 0:
        globalvars["screen"] = "cone"
        anim_manager["entercone_timer"] = -1

    target_fps = options["cone_fps"] if globalvars["screen"] != "menu" else options["menu_fps"]
    frame_time = 1.0 / target_fps
    ratio_to_sixty = target_fps/60

    if is_window_coned and globalvars["screen"] != "cone":
        glutReshapeWindow(1600,900)
        glutPositionWindow(int((1920/2)-(1600/2)),int((1080/2)-(900/2)))
        window_size = (1600, 900)
        window_size = (int(window_size[0]*RATIO), int(window_size[1]*RATIO))
        target_fps = options["menu_fps"]
        frame_time = 1.0 / target_fps
        ratio_to_sixty = target_fps/60
        pygame.mixer.music.set_pos(0)
        is_window_coned = False
    elif globalvars["screen"] == "cone" and not is_window_coned:
        glutReshapeWindow(cone_win_w,cone_win_h)
        glutPositionWindow(int((1920/2)-(cone_win_w/2)),0 if cone_win_w == cone_win_h else int((1080/2)-(cone_win_h/2)))
        window_size = (cone_win_w,cone_win_h)
        window_size = (int(window_size[0]*RATIO), int(window_size[1]*RATIO))
        target_fps = options["cone_fps"]
        frame_time = 1.0 / target_fps
        ratio_to_sixty = target_fps/60
        pygame.mixer.music.set_pos(0)
        update_factor(0,force=True)
        is_window_coned = True

    # fps limiting
    current_time = time.time()
    delta = current_time - last_frame_time
    if delta < frame_time:
        time.sleep(frame_time - delta)
    last_frame_time = time.time()
    
    # clear buffers with black background
    gl.glClearColor(0.0, 0.0, 0.0, 1.0)
    gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)
    gl.glLoadIdentity()
    
    # draw background based on sphere/cone state
    if globalvars["screen"] == "menu":
        draw_background_quad(texture_manager["bg_tex"], apply_scale=True)
    
    # update light position to move with camera
    gl.glLight(gl.GL_LIGHT0, gl.GL_POSITION, (camera.pos[0] + 100, camera.pos[1] + 100, camera.pos[2] + 100, 1.0))
    
    camera.update()
    camera.apply()
    
    # update hover animations
    update_hover_animations()
    
    # update colors based on hover state
    if globalvars["cube_active"]:
        ButtonCube.color = (0.0, 1.0, 1.0)
    elif hover_manager["cube"] and globalvars["screen"] == "menu":
        gl.glDisable(gl.GL_LIGHTING)
        ButtonCube.color = (1.0,0,0)
        ButtonCube.render()
        gl.glEnable(gl.GL_LIGHTING)
    else:
        ButtonCube.color = (0.5, 0.5, 0.5)
        
    blink_frames = anim_manager["entercone_blink_frames"]
    ButtonSphere.color = (1.0, 0.0, 0.0) if hover_manager["sphere"] and globalvars["screen"] == "menu" else (0.5, 0.5, 0.5)
    ButtonCone.color   = (1.0, 0.0, 0.0) if hover_manager["cone"] and globalvars["screen"] == "menu" and (anim_manager["entercone_timer"] in blink_frames) else (0.5, 0.5, 0.5)
    
    if hover_manager["sphere"] and globalvars["screen"] == "menu":
        gl.glDisable(gl.GL_LIGHTING)
        ButtonSphere.render()
        gl.glEnable(gl.GL_LIGHTING)

    if hover_manager["cone"] and globalvars["screen"] == "menu" and (anim_manager["entercone_timer"] in blink_frames):
        gl.glDisable(gl.GL_LIGHTING)
        ButtonCone.render()
        gl.glEnable(gl.GL_LIGHTING)
    
    # update cube position based on state
    if globalvars["cube_active"] and globalvars["screen"] == "menu":
        # move up when clicked
        globalvars["cube_angle"] = (globalvars["cube_angle"] + (0.15 * ratio_to_sixty)) % 360
        ButtonCube.rotation = [
            0,
            globalvars["cube_angle"],
            0
        ]
        # save original size for hover animation
        orig_cube_size  = ButtonCube.size
        ButtonCube.size = orig_cube_size * hover_manager["scale"]['cube']
        # disable lighting for cube
        gl.glDisable(gl.GL_LIGHTING)
        ButtonCube.position=[0,0,0]
        gl.glPushMatrix()
        gl.glLoadIdentity()
        glTranslatef(
            globalvars["initial_positions"]['cube'][0] + 0.4,
            globalvars["initial_positions"]['cube'][1] + 1,
            globalvars["initial_positions"]['cube'][2] - 2
        )
        glScale(1.15,1.15,1.15)
        glRotatef(40,0.7,-0.6,-1)
        ButtonCube.render()
        gl.glPopMatrix()
        ButtonCube.position = (
            globalvars["initial_positions"]['cube'][0] + 0.4,
            globalvars["initial_positions"]['cube'][1] + 0.5,
            globalvars["initial_positions"]['cube'][2] - 1
        )
        gl.glEnable(gl.GL_LIGHTING)
        # restore original size
        ButtonCube.size = orig_cube_size
    else:
        # return to original position
        ButtonCube.rotation = [15, -25, -21]
        if globalvars["screen"] == "menu":
            # save original size for hover animation
            orig_cube_size  = ButtonCube.size
            ButtonCube.size = orig_cube_size * hover_manager["scale"]['cube']
            ButtonCube.render()
            # restore original size
            ButtonCube.size = orig_cube_size
    
    orig_cube_size   = ButtonCube.size
    orig_sphere_size = ButtonSphere.size
    orig_cone_size   = ButtonCone.size
    orig_cone_height = ButtonCone.height
    
    ButtonCube.size   = orig_cube_size   * hover_manager["scale"]['cube']
    ButtonSphere.size = orig_sphere_size * hover_manager["scale"]['sphere']
    ButtonCone.size   = orig_cone_size   * hover_manager["scale"]['cone']
    ButtonCone.height = orig_cone_height * hover_manager["scale"]['cone']
    if globalvars["screen"] == "menu":
        ButtonSphere.render()
        ButtonCone.render()
        glDisable(GL_FOG)
    
    ButtonCube.size   = orig_cube_size
    ButtonSphere.size = orig_sphere_size
    ButtonCone.size   = orig_cone_size
    ButtonCone.height = orig_cone_height

    pygame.mixer.music.set_volume(0 if (globalvars["pull_mode"] or globalvars["mute_music"]) else options["music_volume"])

    if globalvars["screen"] == "cone":
        viewport = gl.glGetIntegerv(gl.GL_VIEWPORT)
        glEnable(GL_FOG)
        glFogi(GL_FOG_MODE,GL_LINEAR)
        glFogf(GL_FOG_START,options["fog_start"])
        glFogf(GL_FOG_END,options["fog_end"])
        globalvars["connection_time"] += 1
        if globalvars["allow_pulling"] and globalvars["connected"]:
            if globalvars["pull_timer"] > 0:
                globalvars["pull_timer"] -= 1
            if globalvars["pull_timer"] == 0:
                if not globalvars["pull_mode"]:
                    if random.randint(0,4) == 2:
                        globalvars["pull_mode"] = True
                        play_sound('assets/sound/click.wav')
                        globalvars["pull_timer"] = int(random.randint(500,1000) * ratio_to_sixty)
                    else:
                        globalvars["pull_timer"] = int(random.randint(100,3000) * ratio_to_sixty)
                elif globalvars["pull_mode"]:
                    if random.randint(0,2) == 2:
                        globalvars["pull_mode"] = False
                        play_sound('assets/sound/click_low.wav')
                        globalvars["pull_timer"] = int(random.randint(1000,5000) * ratio_to_sixty)
                    else:
                        globalvars["pull_timer"] = int(random.randint(500,1000) * ratio_to_sixty)

        if globalvars["connection_time"] < 1:
            reshape(window_size[1], window_size[1])
            shapen = True
        else:
            reshape(*window_size)
            shapen = False
        if globalvars["connection_time"] > globalvars["connection_buffer"] * ratio_to_sixty:
            globalvars["connected"] = True

        # pull the music too
        if globalvars["pull_mode"]:
            pygame.mixer.music.set_pos(0)

        # draw grid
        draw_grid()
        gl.glDisable(gl.GL_LIGHTING)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        draw_tracking_cone()
        draw_tracked_sphere()
        gl.glEnable(gl.GL_LIGHTING)
        # render all active blue boxes
        for box in object_manager["blue_boxes"]:
            gl.glDisable(gl.GL_LIGHTING)
            box.render()
            gl.glEnable(gl.GL_LIGHTING)
        for floater in object_manager["floaters"]:
            floater.update()
            floater.object.render()

        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glPushMatrix()
        gl.glLoadIdentity()
        gl.glOrtho(0, viewport[2], 0, viewport[3], -1, 1)

        # save modelview matrix and reset it
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glPushMatrix()
        gl.glLoadIdentity()

        # disable depth test so quad draws on top
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_LIGHTING)
        

        # enable blending for transparency
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

        # enable and bind the texture
        gl.glEnable(gl.GL_TEXTURE_2D)
        gl.glBindTexture(gl.GL_TEXTURE_2D, texture_manager["overlay_tex"])

        # make overlay transparent
        gl.glColor4f(1.0, 1.0, 1.0, 0.035)

        gl.glBegin(gl.GL_QUADS)
        gl.glTexCoord2f(0.0,0.0); gl.glVertex2f(0, 0)
        gl.glTexCoord2f(1.0,0.0); gl.glVertex2f(viewport[2], 0)
        gl.glTexCoord2f(1.0, 1.0); gl.glVertex2f(viewport[2], viewport[3])
        gl.glTexCoord2f(0.0, 1.0); gl.glVertex2f(0, viewport[3])
        gl.glEnd()

        # draw letterbox bars on top of the overlay
        screen_width = viewport[2]
        screen_height = viewport[3]

        # render text overlays using text2d
        gl.glDisable(gl.GL_TEXTURE_2D)

        if globalvars["connected"]:
            draw_pygame_text("located",(1,-1))
            draw_pygame_text("validators",(4,49))
            draw_pygame_text("x",(33,89))
            draw_pygame_text("y",(33,131))
            draw_pygame_text("z",(30,170))
            draw_pygame_text("metalreg",(11,215))
            # metal reg
            draw_pygame_text("metalreg2",(208,217))
            # coords
            draw_pygame_text("x2",(61,90))
            draw_pygame_text("y2",(58,132))
            draw_pygame_text("z2",(57,171))
        else:
            if (random.random() > 0.75):
                if not options["disable_flashing"]:
                    gl.glColor4f(0.0, 0.0, 0.0, 1.0)
                    gl.glBegin(gl.GL_QUADS)
                    gl.glVertex2f(0,0)
                    gl.glVertex2f(screen_width,0)
                    gl.glVertex2f(screen_width,screen_height)
                    gl.glVertex2f(0,screen_height)
                    gl.glEnd()
                draw_pygame_text("connecting",(-19,480))

        if globalvars["pull_mode"]:
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

            gl.glEnable(gl.GL_TEXTURE_2D)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture_manager["pull_tex"])
            
            text_color = rgb2color(clr_orange[0],clr_orange[1],clr_orange[2])
            gl.glColor4f(text_color[0],text_color[1],text_color[2],1.0)

            gl.glBegin(gl.GL_QUADS)
            gl.glTexCoord2f(1.0, 1.0); gl.glVertex2f(viewport[2], 0)
            gl.glTexCoord2f(1.0, 0.0); gl.glVertex2f(viewport[2], viewport[3])
            gl.glTexCoord2f(0.0, 0.0); gl.glVertex2f(0, viewport[3])
            gl.glTexCoord2f(0.0, 1.0); gl.glVertex2f(0, 0)
            gl.glEnd()
            gl.glDisable(gl.GL_TEXTURE_2D)
            gl.glDisable(gl.GL_BLEND)
            
        gl.glEnable(gl.GL_DEPTH_TEST)

        # restore projection and modelview matrices
        gl.glMatrixMode(gl.GL_PROJECTION)
        gl.glPopMatrix()
        gl.glMatrixMode(gl.GL_MODELVIEW)
        gl.glPopMatrix()

    if globalvars["screen"] == "sphere":
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        draw_background_quad(texture_manager["bg_tex_alt"], apply_scale=False)
        pygame.mixer.music.set_volume(0)
        if random.randint(0, 60) > 50:
            # graphicsdriver.render()
            draw_pygame_text("driver_error",(178,422))
    if globalvars["cursor_in_window"] and globalvars["screen"] != "sphere":
        if (globalvars["screen"] == "cone" and not (-1 < anim_manager["exitcone_timer"] < 63)) or globalvars["screen"] != "cone" and not (-1 < anim_manager["entercone_timer"] < 52):
            draw_cursor()

    glutSwapBuffers()
    glutPostRedisplay()

def reshape(width, height):
    if height == 0:
        height = 1
    
    # update viewport and projection
    gl.glViewport(0, 0, width, height)
    gl.glMatrixMode(gl.GL_PROJECTION)
    gl.glLoadIdentity()
    gluPerspective(45.0, float(width)/float(height), 0.1, FARPLANE)
    gl.glMatrixMode(gl.GL_MODELVIEW)

def keyboard(key, x, y):
    global shapen, camera_loadtime
    print(key)
    if key == b'\\': 
        breakpoint()
    if key == b'\x1b':  # escape key
        if globalvars["screen"] == "sphere":
            pygame.mixer.music.set_volume(options["music_volume"])
            globalvars["screen"] = "menu"
        elif globalvars["screen"] == "cone":
            exit_to_menu()
        else:
            os._exit(0)
    if key == b'm': # mute/unmute music
        pygame.mixer.music.set_pos(0)
        globalvars["mute_music"] = not globalvars["mute_music"]
        print(f'[m] mute_music = {globalvars["mute_music"]}')
    if key == b'o' and globalvars["screen"] == "cone": # make a sound of unknown purpose
        play_sound('assets/sound/friend_join.wav')
    if key == b'p' and globalvars["screen"] == "cone": # pull my demos mr freeman
        globalvars["pull_mode"] = not globalvars["pull_mode"]
        play_sound(f'assets/sound/click{"" if globalvars["pull_mode"] else "_low"}.wav')
    if key == b'j':
        if globalvars["screen"] == "cone":
            update_factor(0,force=True)
    if key == b'l': # toggle random pulls
        globalvars["allow_pulling"] = not globalvars["allow_pulling"]
        print(f'[l] allow_pulling = {globalvars["allow_pulling"]}')
    if key == b'k': # toggle refocusing
        globalvars["allow_moving"] = not globalvars["allow_moving"]
        print(f'[k] allow_moving = {globalvars["allow_moving"]}')
    else:
        camera.keys_pressed.add(key)

def keyboard_up(key, x, y):
    if key in camera.keys_pressed:
        camera.keys_pressed.remove(key)

def get_ray_from_mouse(x, y, modelview_matrix=None, projection_matrix=None):
    # get the viewport and projection matrix for ray calculation
    viewport   = gl.glGetIntegerv(gl.GL_VIEWPORT)
    projection = gl.glGetDoublev(gl.GL_PROJECTION_MATRIX)
    modelview  = gl.glGetDoublev(gl.GL_MODELVIEW_MATRIX)

    if globalvars["screen"] == "cone" and modelview_matrix is not None:
        modelview  = modelview_matrix

    if globalvars["screen"] == "cone" and projection_matrix is not None:
        projection  = projection_matrix
    
    # convert window coordinates to normalized device coordinates
    y = viewport[3] - y - 1  # flip y coordinate to match opengl coordinate system
    
    # calculate world space coordinates for near and far points
    near = gluUnProject(x, y, 0.0, modelview, projection, viewport)
    far  = gluUnProject(x, y, 1.0, modelview, projection, viewport)
    
    # calculate normalized ray direction
    ray_dir = np.array(far) - np.array(near)
    ray_dir = ray_dir / np.linalg.norm(ray_dir)
    
    return np.array(near), ray_dir

def aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max):
    # calculate intersection with axis-aligned bounding box
    t_min = float('-inf')
    t_max = float('inf')
    
    for i in range(3):
        if abs(ray_dir[i]) < 1e-8:
            if ray_origin[i] < box_min[i] or ray_origin[i] > box_max[i]:
                return False
        else:
            t1 = (box_min[i] - ray_origin[i]) / ray_dir[i]
            t2 = (box_max[i] - ray_origin[i]) / ray_dir[i]
            
            if t1 > t2:
                t1, t2 = t2, t1
                
            t_min = max(t_min, t1)
            t_max = min(t_max, t2)
            
            if t_min > t_max:
                return False
    
    return True

def mouse_click(button, state, x, y):
    global shapen
    if button == GLUT_LEFT_BUTTON and state == GLUT_DOWN and globalvars["screen"] != "sphere" and not (-1 < anim_manager["entercone_timer"] < 63):
        # get ray from mouse position for intersection testing
        ray_origin, ray_dir = get_ray_from_mouse(x, y, cyan_cone_mv, cyan_cone_pm)
        
        # check intersection with all objects
        if not globalvars["screen"] == "cone" and anim_manager["entercone_timer"] < 0:
            cube_pos  = ButtonCube.position
            cube_size = 1.25
            box_min   = np.array([cube_pos[0], cube_pos[1], cube_pos[2]])
            box_max   = np.array([cube_pos[0] + cube_size, cube_pos[1] + cube_size, cube_pos[2] + cube_size])
            
            # handle cube interaction
            if aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max):
                if not globalvars["cube_active"]:
                    globalvars["cube_active"] = True
                globalvars["cube_angle"] = 0
                play_sound('assets/sound/friend_join.wav')
                return
            
            # handle sphere interaction
            sphere_pos    = ButtonSphere.position
            sphere_radius = 0.85

            # box_min = np.array([sphere_pos[0], sphere_pos[1], sphere_pos[2]])
            # box_max = np.array([sphere_pos[0] + sphere_radius, sphere_pos[1] + sphere_radius, sphere_pos[2] + sphere_radius])
            box_min       = np.array([sphere_pos[0] - sphere_radius/1.25, sphere_pos[1] - sphere_radius/1.25, sphere_pos[2] - sphere_radius/1.25])
            box_max       = np.array([sphere_pos[0] + sphere_radius/1.25, sphere_pos[1] + sphere_radius/1.25, sphere_pos[2] + sphere_radius/1.25])
            
            if aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max):
                globalvars["screen"] = "sphere"  # toggle sphere state
                return

            # handle cone interaction
            cone_pos    = ButtonCone.position
            cone_radius = 0.5
            cone_height = 1

            # box_min = np.array([cone_pos[0], cone_pos[1], cone_pos[2]])
            # box_max = np.array([cone_pos[0] + cone_radius, cone_pos[1] + cone_height, cone_pos[2] + cone_radius])
            box_min     = np.array([cone_pos[0] - cone_radius/1.5, cone_pos[1], cone_pos[2] - cone_radius/1.5])
            box_max     = np.array([cone_pos[0] + cone_radius/1.5, cone_pos[1] + cone_height, cone_pos[2] + cone_radius/1.5])
            
            if aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max):
                play_sound('assets/sound/cone.wav',min(options["sfx_volume"]*2,1))
                # time.sleep(globalvars["cone_sleep_timer"])
                anim_manager["entercone_timer"] = 64
                return
        elif globalvars["screen"] == "cone" and anim_manager["exitcone_timer"] < 0:
            # handle cone interaction
            exitcone_pos    = cyan_cone.position
            exitcone_radius = 0.7
            exitcone_height = 1.4

            box_min = np.array([exitcone_pos[0], exitcone_pos[1], exitcone_pos[2]])
            box_max = np.array([exitcone_pos[0] + exitcone_radius, exitcone_pos[1] + exitcone_height, exitcone_pos[2] + exitcone_radius])

            if aabb_ray_intersection(ray_origin, ray_dir, box_min, box_max):
                play_sound('assets/sound/cone.wav',min(options["sfx_volume"]*2,1))
                anim_manager["exitcone_timer"] = 72
                return

def entry_func(state):
    globalvars["cursor_in_window"] = True if state else False

def anim_timer_func(value):
    if anim_manager["exitcone_timer"] > 0:
        anim_manager["exitcone_timer"] -= 1
    if anim_manager["entercone_timer"] > 0:
        anim_manager["entercone_timer"] -= 1
    glutTimerFunc(int(1000/30),anim_timer_func,0)

def main():
    # initialize opengl and create window
    glutInit()
    glutInitDisplayMode(GLUT_RGBA | GLUT_DOUBLE | GLUT_DEPTH)
    
    # calculate window position for center placement
    screen_width  = glutGet(GLUT_SCREEN_WIDTH)
    screen_height = glutGet(GLUT_SCREEN_HEIGHT)
    window_x      = (screen_width - window_size[0]) // 2
    window_y      = (screen_height - window_size[1]) // 2
    
    # set window properties
    glutInitWindowSize(*window_size)
    glutInitWindowPosition(window_x, window_y)
    glutCreateWindow(b"sourcebox.exe")
    # pygame.display.set_mode((1600,900),pygame.OPENGL)
    
    # initialize opengl state and resources
    init()
    
    # hide the cursor
    glutSetCursor(GLUT_CURSOR_NONE)
    
    # register callback functions
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutKeyboardUpFunc(keyboard_up)
    glutPassiveMotionFunc(motion_func)
    glutMotionFunc(motion_func)
    glutEntryFunc(entry_func)
    glutMouseFunc(mouse_click)  # register mouse click handler
    
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    
    # start timers
    glutTimerFunc(100, update_factor, 0)
    glutTimerFunc(int(1000/30), anim_timer_func, 0)
    # set background color and start main loop
    gl.glClearColor(0,0,0, 1.0)  # black background
    glutMainLoop()

if __name__ == "__main__":
    main()

