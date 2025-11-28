import cv2
import mediapipe as mp
import random
import time
import numpy as np
import os
import threading
import json
import math
import sys
import traceback
import pygame 
from dotenv import load_dotenv

# --- 1. CONSOLE FIX ---
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

load_dotenv()

# --- 2. CONFIGURATION ---
CAMERA_INDEX = 1
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "your_openai_api_key")

# --- 3. DYNAMIC PATH SOLVER (WORKS FOR EXE & SCRIPT) ---
# This block determines the folder where the game is running
if getattr(sys, 'frozen', False):
    # If running as a compiled .exe file
    BASE_DIR = os.path.dirname(sys.executable)
else:
    # If running as a standard .py script
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Construct paths relative to that folder
PATH_BG_MUSIC = os.path.join(BASE_DIR, "full music.mp3")
PATH_GAME_FINISH = os.path.join(BASE_DIR, "game finish.mp3")
PATH_POWERDOWN = os.path.join(BASE_DIR, "powerdown.mp3")
PATH_POWERUP = os.path.join(BASE_DIR, "powerup.mp3")

# --- COLORS ---
CYAN = (255, 255, 0)      
GOLD = (0, 215, 255)      
NEON_GREEN = (50, 255, 50)
ELECTRIC_WHITE = (255, 255, 255)
RED = (0, 0, 255)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
MAGENTA = (255, 0, 255)
GRID_COLOR = (40, 40, 40) 
WARNING_ORANGE = (0, 165, 255)

# --- SCREEN SETUP ---
WIDTH, HEIGHT = 1280, 720 
try:
    from screeninfo import get_monitors
    monitor = get_monitors()[0]
    WIDTH, HEIGHT = monitor.width, monitor.height
except: pass

# --- CONSTANTS ---
HOVER_TIME_REQUIRED = 0.8
TOTAL_QUESTIONS = 10

# --- STATES ---
STATE_MODE_SELECT = "MODE_SELECT"
STATE_NAME_ENTRY = "NAME_ENTRY"
STATE_START_SCREEN = "START_SCREEN"
STATE_LOADING_QUESTION = "LOADING_QUESTION"
STATE_QUESTION_TIME = "QUESTION_TIME"
STATE_FEEDBACK_TIME = "FEEDBACK_TIME"
STATE_GAME_OVER = "GAME_OVER"

# --- MEDIAPIPE ---
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=2, min_detection_confidence=0.5, min_tracking_confidence=0.5)
mp_selfie_segmentation = mp.solutions.selfie_segmentation
selfie_segmentation = mp_selfie_segmentation.SelfieSegmentation(model_selection=0)

# --- OPENAI ---
client = None
try:
    import openai
    if OPENAI_API_KEY:
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
except: pass

# --- SOUND INITIALIZATION ---
sfx_powerup = None
sfx_powerdown = None
sfx_game_finish = None

def init_audio():
    global sfx_powerup, sfx_powerdown, sfx_game_finish
    try:
        # Low latency buffer setup
        pygame.mixer.pre_init(44100, -16, 2, 1024)
        pygame.mixer.init()
        
        if os.path.exists(PATH_POWERUP):
            sfx_powerup = pygame.mixer.Sound(PATH_POWERUP)
            sfx_powerup.set_volume(1.0)
        else:
            print(f"Warning: Missing {PATH_POWERUP}")
            
        if os.path.exists(PATH_POWERDOWN):
            sfx_powerdown = pygame.mixer.Sound(PATH_POWERDOWN)
            sfx_powerdown.set_volume(1.0)
        else:
            print(f"Warning: Missing {PATH_POWERDOWN}")
            
        if os.path.exists(PATH_GAME_FINISH):
            sfx_game_finish = pygame.mixer.Sound(PATH_GAME_FINISH)
            sfx_game_finish.set_volume(1.0)
        else:
            print(f"Warning: Missing {PATH_GAME_FINISH}")

        if os.path.exists(PATH_BG_MUSIC):
            pygame.mixer.music.load(PATH_BG_MUSIC)
            pygame.mixer.music.set_volume(0.5)
            pygame.mixer.music.play(-1)
        else:
            print(f"Warning: Missing {PATH_BG_MUSIC}")
            
    except Exception as e:
        print(f"Audio Init Error: {e}")

# ==========================================
#      VISUAL EFFECTS
# ==========================================

def draw_parallax_bg(img, head_x_norm, head_y_norm):
    h, w, _ = img.shape
    move_range = 50 
    off_x = int((0.5 - head_x_norm) * move_range)
    off_y = int((0.5 - head_y_norm) * move_range)
    
    spacing = 80
    for x in range(-move_range, w + move_range, spacing):
        final_x = x + off_x
        cv2.line(img, (final_x, 0), (final_x, h), GRID_COLOR, 1)
    for y in range(-move_range, h + move_range, spacing):
        final_y = y + off_y
        cv2.line(img, (0, final_y), (w, final_y), GRID_COLOR, 1)
    for i in range(0, w, 100):
        for j in range(0, h, 100):
            r_off_x = (i * 7) % 80
            r_off_y = (j * 3) % 80
            px = i + r_off_x + int(off_x * 1.5)
            py = j + r_off_y + int(off_y * 1.5)
            cv2.circle(img, (px % w, py % h), 2, (80, 80, 80), -1)

def apply_chromatic_aberration(img, intensity):
    if intensity <= 0: return img
    b, g, r = cv2.split(img)
    b_shifted = np.roll(b, intensity, axis=1)
    r_shifted = np.roll(r, -intensity, axis=1)
    return cv2.merge((b_shifted, g, r_shifted))

def draw_lightning_line(img, p1, p2, color, thickness=2, clip_rect=None):
    x1, y1 = p1
    x2, y2 = p2
    dist = math.hypot(x2 - x1, y2 - y1)
    if dist < 10: return
    steps = int(dist / 20) + 1
    points = [(x1, y1)]
    for i in range(1, steps):
        t = i / steps
        base_x = x1 + (x2 - x1) * t
        base_y = y1 + (y2 - y1) * t
        jx = base_x + random.randint(-20, 20)
        jy = base_y + random.randint(-20, 20)
        points.append((int(jx), int(jy)))
    points.append((x2, y2))
    if clip_rect:
        rx, ry, rw, rh = clip_rect
        points = [(max(rx, min(rx+rw, px)), max(ry, min(ry+rh, py))) for px, py in points]
    for i in range(len(points)-1):
        cv2.line(img, points[i], points[i+1], color, thickness+4) 
        cv2.line(img, points[i], points[i+1], WHITE, 2) 

def draw_plasma_ball(img, pos, color, radius=25):
    cx, cy = pos
    cv2.circle(img, (cx, cy), radius, color, -1)
    cv2.circle(img, (cx, cy), int(radius*0.7), WHITE, -1)
    for _ in range(6):
        angle = random.uniform(0, 2*math.pi)
        dist = random.randint(radius, radius+15)
        ex = int(cx + math.cos(angle) * dist)
        ey = int(cy + math.sin(angle) * dist)
        cv2.line(img, (cx, cy), (ex, ey), WHITE, 2)

# --- PLAYER CLASS ---
class Player:
    def __init__(self, player_id, screen_rect):
        self.player_id = player_id
        self.screen_rect = screen_rect 
        self.name = "" 
        self.temp_name = ""
        self.score = 0
        self.game_state = STATE_MODE_SELECT
        self.is_multiplayer = False
        self.is_ready = False
        
        self.current_question_text = ""
        self.correct_answer_value = None
        self.answer_options = []
        self.feedback_message = ""
        self.questions_answered = 0
        
        self.cursor_pos = (-1000, -1000) 
        self.is_hand_active = False
        self.head_pos_norm = (0.5, 0.5) 
        
        self.hover_start_time = 0
        self.hover_target_id = None
        self.color = CYAN if player_id == 1 else MAGENTA
        
        self.streak = 0
        self.powerup_available = False
        self.powerup_used_this_round = False
        
        self.blast_timer = 0
        self.shake_magnitude = 0
        
        self.is_fetching = False
        self.next_data = None
        self.finish_sound_played = False
        
        self.mp_warning_timer = 0

    def trigger_blast(self):
        self.blast_timer = 15 
        
    def trigger_shake(self, amount=15):
        self.shake_magnitude = amount

    def reset_game(self):
        self.score = 0
        self.streak = 0
        self.questions_answered = 0
        self.is_ready = False
        self.powerup_available = False
        self.game_state = STATE_MODE_SELECT
        self.name = ""
        self.temp_name = ""
        self.powerup_used_this_round = False
        self.blast_timer = 0
        self.is_fetching = False
        self.next_data = None
        self.is_hand_active = False
        self.finish_sound_played = False
        self.mp_warning_timer = 0

player1 = Player(1, (0,0,WIDTH,HEIGHT))
player2 = Player(2, (WIDTH//2,0,WIDTH//2,HEIGHT))

# --- VFX APPLICATOR ---
def apply_player_vfx(frame, p):
    px, py, pw, ph = p.screen_rect
    
    if p.shake_magnitude > 0:
        dx = random.randint(-p.shake_magnitude, p.shake_magnitude)
        dy = random.randint(-p.shake_magnitude, p.shake_magnitude)
        roi = frame[py:py+ph, px:px+pw].copy()
        M = np.float32([[1, 0, dx], [0, 1, dy]])
        shaken_roi = cv2.warpAffine(roi, M, (pw, ph))
        frame[py:py+ph, px:px+pw] = shaken_roi
        p.shake_magnitude = int(p.shake_magnitude * 0.85)

    if p.blast_timer > 0:
        sub_img = frame[py:py+ph, px:px+pw]
        white_rect = np.full(sub_img.shape, NEON_GREEN, dtype=np.uint8)
        alpha = (p.blast_timer / 15.0) * 0.5
        cv2.addWeighted(white_rect, alpha, sub_img, 1.0 - alpha, 0, sub_img)
        frame[py:py+ph, px:px+pw] = sub_img
        for _ in range(3):
            lp1 = (px + random.randint(0, pw), py + random.randint(0, ph))
            lp2 = (px + random.randint(0, pw), py + random.randint(0, ph))
            draw_lightning_line(frame, lp1, lp2, ELECTRIC_WHITE, 2, clip_rect=p.screen_rect)
        p.blast_timer -= 1
    
    if p.hover_start_time > 0:
        elapsed = time.time() - p.hover_start_time
        prog = min(elapsed / HOVER_TIME_REQUIRED, 1.0)
        if prog > 0.5:
            intensity = int((prog - 0.5) * 20)
            if intensity > 0:
                roi = frame[py:py+ph, px:px+pw]
                glitched_roi = apply_chromatic_aberration(roi, intensity)
                frame[py:py+ph, px:px+pw] = glitched_roi

# --- AR HOLOGRAM ---
def apply_ar_effect(frame, mask, p1, p2):
    bg_layer = np.zeros_like(frame)
    head_x = p1.head_pos_norm[0]
    head_y = p1.head_pos_norm[1]
    if p1.is_multiplayer and p2.is_hand_active:
         head_x = (p1.head_pos_norm[0] + p2.head_pos_norm[0]) / 2
         head_y = (p1.head_pos_norm[1] + p2.head_pos_norm[1]) / 2
    draw_parallax_bg(bg_layer, head_x, head_y)
    
    real_bg_dark = cv2.addWeighted(frame, 0.3, np.zeros_like(frame), 0.7, 0)
    final_bg = cv2.add(real_bg_dark, bg_layer)
    
    p1_col = GOLD if p1.streak >= 3 else CYAN
    p2_col = GOLD if p2.streak >= 3 else MAGENTA
    
    holo_color_layer = np.zeros_like(frame)
    cv2.rectangle(holo_color_layer, (0,0), (p1.screen_rect[2], HEIGHT), p1_col, -1)
    if p1.is_multiplayer:
        cv2.rectangle(holo_color_layer, (p2.screen_rect[0], 0), (WIDTH, HEIGHT), p2_col, -1)
    
    person = cv2.bitwise_and(frame, frame, mask=(mask*255).astype(np.uint8))
    holo_blend = cv2.addWeighted(person, 0.5, holo_color_layer, 0.5, 0)
    
    bg_masked = cv2.bitwise_and(final_bg, final_bg, mask=((1-mask)*255).astype(np.uint8))
    final = cv2.add(bg_masked, cv2.bitwise_and(holo_blend, holo_blend, mask=(mask*255).astype(np.uint8)) )
    
    return final

# --- UI DRAWING ---
def draw_neon_text(img, text, pos, scale=1.0, color=WHITE, thickness=2):
    font = cv2.FONT_HERSHEY_SIMPLEX
    (w, h), _ = cv2.getTextSize(text, font, scale, thickness)
    x, y = int(pos[0] - w//2), int(pos[1])
    cv2.putText(img, text, (x+3, y+3), font, scale, BLACK, thickness+4, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), font, scale, color, thickness, cv2.LINE_AA)

def update_button(img, p, rect, text, btn_id, color=CYAN, font_scale=1.0):
    if not p.is_hand_active: return False

    px, py, pw, ph = p.screen_rect
    rx, ry, rw, rh = rect
    rx = max(px, min(px+pw-rw, rx)) 
    
    x, y, w, h = rx, ry, rw, rh
    cx, cy = p.cursor_pos
    
    is_hovering = (x < cx < x+w) and (y < cy < y+h)
    clicked = False
    
    pulse = int(math.sin(time.time()*10)*2)
    cv2.rectangle(img, (x-pulse, y-pulse), (x+w+pulse, y+h+pulse), BLACK, -1)
    border_col = WHITE if is_hovering else color
    cv2.rectangle(img, (x, y), (x+w, y+h), border_col, 3)
    
    if is_hovering:
        if p.hover_target_id != btn_id:
            p.hover_target_id = btn_id
            p.hover_start_time = time.time()
        
        elapsed = time.time() - p.hover_start_time
        prog = min(elapsed / HOVER_TIME_REQUIRED, 1.0)
        
        fill = int(w * prog)
        overlay = img.copy()
        cv2.rectangle(overlay, (x, y), (x+fill, y+h), color, -1)
        cv2.addWeighted(overlay, 0.6, img, 0.4, 0, img)
        
        if prog >= 1.0:
            clicked = True
            p.hover_start_time = 0
            p.hover_target_id = None
    else:
        if p.hover_target_id == btn_id: p.hover_target_id = None
            
    draw_neon_text(img, text, (x+w//2, y+h//2+15), font_scale, WHITE, 3)
    return clicked

# --- KEYBOARD ---
KEYBOARD_KEYS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
def draw_keyboard(img, p):
    px, py, pw, ph = p.screen_rect
    
    # KEYPAD RESIZING LOGIC
    if p.is_multiplayer:
        key_size = 62   
        gap = 12        
        font_sc = 0.9
        start_y_offset = 220
    else:
        key_size = 85 
        gap = 20    
        font_sc = 1.2
        start_y_offset = 180

    keys_per_row = 6
    total_w = (keys_per_row * key_size) + ((keys_per_row - 1) * gap)
    start_x = px + (pw - total_w) // 2
    start_y = py + 300
    
    # Text Box
    box_w = int(total_w * 0.8)
    box_x = px + (pw - box_w) // 2
    cv2.rectangle(img, (box_x, py+start_y_offset), (box_x+box_w, py+start_y_offset+60), BLACK, -1)
    cv2.rectangle(img, (box_x, py+start_y_offset), (box_x+box_w, py+start_y_offset+60), p.color, 3)
    draw_neon_text(img, p.temp_name + "|", (px+pw//2, py+start_y_offset+45), font_sc, WHITE)
    
    # Draw Keys
    for i, char in enumerate(KEYBOARD_KEYS):
        row, col = divmod(i, keys_per_row)
        x = start_x + col * (key_size + gap)
        y = start_y + row * (key_size + gap)
        if update_button(img, p, (x, y, key_size, key_size), char, f"k_{char}_{p.player_id}", p.color, font_sc):
            if len(p.temp_name) < 8: p.temp_name += char
            
    # Control Buttons (DEL / OK)
    btn_w = int(140 if not p.is_multiplayer else 100)
    btn_h = int(70 if not p.is_multiplayer else 50)
    ctrl_y = start_y + 5 * (key_size + gap) + 10
    
    if update_button(img, p, (start_x, ctrl_y, btn_w, btn_h), "DEL", f"kd_{p.player_id}", RED, 0.8):
        p.temp_name = p.temp_name[:-1]
    if update_button(img, p, (start_x + total_w - btn_w, ctrl_y, btn_w, btn_h), "OK", f"ko_{p.player_id}", NEON_GREEN, 0.8):
        if len(p.temp_name) > 0:
            p.name = p.temp_name
            p.game_state = STATE_START_SCREEN

# --- WORKER THREAD ---
def fetch_question_task(player):
    fallback = [
        {"question": "Force unit?", "options": ["Newton", "Joule", "Watt"], "correct_option_text": "Newton"},
        {"question": "E=mc^2?", "options": ["Einstein", "Bohr", "Tesla"], "correct_option_text": "Einstein"},
        {"question": "H2O is?", "options": ["Water", "Gas", "Acid"], "correct_option_text": "Water"},
        {"question": "Gravity?", "options": ["9.8 m/s2", "10 m/s2", "5 m/s2"], "correct_option_text": "9.8 m/s2"},
        {"question": "Red Planet?", "options": ["Mars", "Venus", "Saturn"], "correct_option_text": "Mars"}
    ]
    data = random.choice(fallback)
    if client:
        try:
            res = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": "Generate 1 physics MCQ JSON: {\"question\": \"...\", \"options\": [\"A\", \"B\", \"C\"], \"correct_option_text\": \"A\"}"}]
            ).choices[0].message.content.strip()
            data = json.loads(res.replace("```json", "").replace("```", "").strip())
        except: pass
    player.next_data = data

def setup_question(p, data):
    p.current_question_text = data["question"]
    p.correct_answer_value = data["correct_option_text"]
    p.answer_options = []
    opts = data["options"][:3]; random.shuffle(opts)
    px, py, pw, ph = p.screen_rect
    box_w = int(200 if p.is_multiplayer else 240)
    box_h = 80
    gap = 15
    total_w = (len(opts) * box_w) + ((len(opts)-1) * gap)
    start_x = px + (pw - total_w) // 2
    start_y = py + ph // 2 + 80
    for i, t in enumerate(opts):
        rect = (start_x + i*(box_w+gap), start_y, box_w, box_h)
        p.answer_options.append({'text': t, 'rect': rect, 'visible': True, 'id': f"q{p.questions_answered}_{i}_{p.player_id}"})
    p.game_state = STATE_QUESTION_TIME
    p.powerup_used_this_round = False

# --- MAIN LOOP ---
def main():
    init_audio()
    cap = cv2.VideoCapture(CAMERA_INDEX)
    cv2.namedWindow("Game", cv2.WND_PROP_FULLSCREEN)
    cv2.setWindowProperty("Game", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)
    
    while True:
        try:
            success, frame = cap.read()
            if not success: continue
            frame = cv2.resize(frame, (WIDTH, HEIGHT))
            frame = cv2.flip(frame, 1)
            
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mask = selfie_segmentation.process(rgb).segmentation_mask
            
            frame = apply_ar_effect(frame, mask, player1, player2)
            res = hands.process(rgb)
            
            player1.is_hand_active = False
            player2.is_hand_active = False

            if res.multi_hand_landmarks:
                for i, marks in enumerate(res.multi_hand_landmarks):
                    if not player1.is_multiplayer:
                        if i > 0: continue # SINGLE PLAYER: Use only first hand
                        p = player1
                    else:
                        x_norm = marks.landmark[0].x
                        if x_norm < 0.5: p = player1
                        else: p = player2
                    
                    p.is_hand_active = True
                    p.head_pos_norm = (marks.landmark[0].x, marks.landmark[0].y)
                    tip = marks.landmark[8]
                    tx, ty = int(tip.x*WIDTH), int(tip.y*HEIGHT)
                    cx, cy = p.cursor_pos
                    if cx < 0: p.cursor_pos = (tx, ty)
                    else: p.cursor_pos = (int(cx*0.6 + tx*0.4), int(cy*0.6 + ty*0.4))
                    px, py, pw, ph = p.screen_rect
                    p.cursor_pos = (max(px, min(px+pw, p.cursor_pos[0])), max(py, min(py+ph, p.cursor_pos[1])))
                    
                    draw_lightning_line(frame, (px+pw//2, HEIGHT), p.cursor_pos, p.color, clip_rect=p.screen_rect)
                    draw_plasma_ball(frame, p.cursor_pos, p.color)
                    
                    if p.powerup_available and not p.powerup_used_this_round and p.game_state == STATE_QUESTION_TIME:
                        if marks.landmark[4].y < marks.landmark[3].y and marks.landmark[20].y > marks.landmark[18].y:
                            p.powerup_used_this_round = True
                            p.powerup_available = False
                            p.trigger_shake(15)
                            wrongs = [o for o in p.answer_options if o['text']!=p.correct_answer_value and o['visible']]
                            if wrongs: random.choice(wrongs)['visible'] = False

            players = [player1]
            if player1.is_multiplayer: 
                players = [player1, player2]
                cv2.line(frame, (WIDTH//2, 0), (WIDTH//2, HEIGHT), WHITE, 3)

            for p in players: apply_player_vfx(frame, p)

            for p in players:
                px, py, pw, ph = p.screen_rect
                
                draw_neon_text(frame, f"{p.name}", (px+60, py+50), 0.9, p.color)
                draw_neon_text(frame, f"Scr: {p.score}", (px+60, py+90), 0.8, WHITE)
                if p.streak >= 3: draw_neon_text(frame, f"STREAK {p.streak}", (px+pw-120, py+50), 0.8, GOLD)
                
                if p.game_state not in [STATE_MODE_SELECT, STATE_GAME_OVER]:
                    if update_button(frame, p, (px+80, py+150, 100, 50), "HOME", f"home_{p.player_id}", RED, 0.7):
                        if not p.is_multiplayer:
                            p.reset_game()
                        else:
                            p.mp_warning_timer = 40 
                
                if p.mp_warning_timer > 0:
                    draw_neon_text(frame, "FINISH GAME FIRST!", (px+pw//2, py+ph//2), 1.5, WARNING_ORANGE)
                    p.mp_warning_timer -= 1

                if p.game_state == STATE_MODE_SELECT:
                    if p.player_id == 1:
                        draw_neon_text(frame, "VS QUIZ", (WIDTH//2, 100), 2.5, GOLD)
                        if update_button(frame, p, (WIDTH//2-180, 300, 360, 100), "1 PLAYER", "m1", CYAN, 1.2):
                            p.is_multiplayer = False; p.game_state = STATE_NAME_ENTRY; p.temp_name = ""
                            player1.screen_rect = (0,0,WIDTH,HEIGHT)
                        if update_button(frame, p, (WIDTH//2-180, 450, 360, 100), "2 PLAYER", "m2", MAGENTA, 1.2):
                            p.is_multiplayer = True; player1.is_multiplayer = True; player2.is_multiplayer = True
                            player1.screen_rect = (0,0,WIDTH//2,HEIGHT)
                            player2.screen_rect = (WIDTH//2,0,WIDTH//2,HEIGHT)
                            player1.game_state = STATE_NAME_ENTRY; player2.game_state = STATE_NAME_ENTRY
                            player1.temp_name = ""; player2.temp_name = ""
                            
                elif p.game_state == STATE_NAME_ENTRY:
                    draw_keyboard(frame, p)
                    
                elif p.game_state == STATE_START_SCREEN:
                    txt = "WAIT" if p.is_ready else "START"
                    if not p.is_ready:
                        if update_button(frame, p, (px+pw//2-100, py+ph//2-40, 200, 80), txt, f"r{p.player_id}", p.color, 1.2):
                            p.is_ready = True
                    else:
                        draw_neon_text(frame, "WAITING...", (px+pw//2, py+ph//2), 1.0, WHITE)
                    
                    active_ready = (player1.is_ready and player2.is_ready) if p.is_multiplayer else player1.is_ready
                    if active_ready:
                        for pl in players:
                            pl.game_state = STATE_LOADING_QUESTION
                            pl.is_ready = False
                            pl.is_fetching = False 
                            
                elif p.game_state == STATE_LOADING_QUESTION:
                    draw_neon_text(frame, "LOADING...", (px+pw//2, py+ph//2), 1.0, p.color)
                    if not p.is_fetching:
                        p.is_fetching = True
                        threading.Thread(target=fetch_question_task, args=(p,), daemon=True).start()
                    if p.next_data:
                        setup_question(p, p.next_data)
                        p.next_data = None
                        p.is_fetching = False
                        
                elif p.game_state == STATE_QUESTION_TIME:
                    q_txt = p.current_question_text
                    if len(q_txt) > 20 and p.is_multiplayer:
                        mid = len(q_txt)//2
                        idx = q_txt.find(" ", mid)
                        if idx == -1: idx = mid
                        l1, l2 = q_txt[:idx], q_txt[idx:]
                        draw_neon_text(frame, l1, (px+pw//2, py+200), 0.9, WHITE)
                        draw_neon_text(frame, l2, (px+pw//2, py+240), 0.9, WHITE)
                    else:
                        draw_neon_text(frame, q_txt, (px+pw//2, py+220), 0.9, WHITE)
                        
                    for opt in p.answer_options:
                        if opt['visible']:
                            if update_button(frame, p, opt['rect'], opt['text'], opt['id'], NEON_GREEN, 0.9):
                                
                                if opt['text'] == p.correct_answer_value:
                                    if p.streak + 1 >= 3:
                                        if sfx_powerup: sfx_powerup.play()
                                else:
                                    if sfx_powerdown: sfx_powerdown.play()
                                
                                if opt['text'] == p.correct_answer_value:
                                    p.score += 1; p.streak += 1
                                    p.feedback_message = "YES!"; p.trigger_blast(); p.trigger_shake(20)
                                    if p.streak >= 3: p.powerup_available = True
                                else:
                                    p.streak = 0; p.powerup_available = False
                                    p.feedback_message = "NO!"; p.trigger_shake(10)

                                p.questions_answered += 1
                                p.game_state = STATE_FEEDBACK_TIME
                                p.feedback_start = time.time()
                                
                elif p.game_state == STATE_FEEDBACK_TIME:
                    col = NEON_GREEN if p.feedback_message=="YES!" else RED
                    draw_neon_text(frame, p.feedback_message, (px+pw//2, py+ph//2), 2.0, col)
                    if time.time() - p.feedback_start > 1.5:
                        if p.questions_answered >= TOTAL_QUESTIONS:
                            p.game_state = STATE_GAME_OVER
                        else:
                            p.game_state = STATE_LOADING_QUESTION
                            
                elif p.game_state == STATE_GAME_OVER:
                    if not p.finish_sound_played:
                        try:
                            pygame.mixer.music.stop() 
                            if sfx_game_finish: sfx_game_finish.play(-1) 
                            p.finish_sound_played = True
                            if p.is_multiplayer:
                                other_p = player2 if p.player_id == 1 else player1
                                other_p.finish_sound_played = True
                        except: pass

                    res = "DONE"
                    if p.is_multiplayer:
                        oth = player2 if p.player_id==1 else player1
                        if p.score > oth.score: res = "WIN"
                        elif p.score < oth.score: res = "LOSE"
                        else: res = "TIED"
                    col = GOLD if res=="WIN" else WHITE
                    draw_neon_text(frame, res, (px+pw//2, py+250), 2.5, col)
                    draw_neon_text(frame, f"{p.score}", (px+pw//2, py+350), 2.0, WHITE)
                    
                    if update_button(frame, p, (px+pw//2-100, py+ph-250, 200, 60), "RESET", f"e{p.player_id}", p.color, 1.2):
                        try:
                            if sfx_game_finish: sfx_game_finish.stop() 
                            pygame.mixer.music.play(-1) 
                        except: pass
                        
                        player1.reset_game(); player2.reset_game()
                        player1.is_multiplayer = False; player1.screen_rect = (0,0,WIDTH,HEIGHT)

            cv2.imshow("Game", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'): break
            
        except Exception:
            traceback.print_exc()
            break

    cap.release()
    cv2.destroyAllWindows()
    hands.close()
    try:
        pygame.mixer.quit()
    except: pass

if __name__ == "__main__":
    main()