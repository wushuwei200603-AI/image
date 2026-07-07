import pyautogui
import cv2
import numpy as np
import time
import win32gui
import win32con
import win32api
import keyboard
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
import traceback
import gc
import os
import random
import math


# ====================== 全局配置 ======================
GAME_WINDOW_LEFT = -6
GAME_WINDOW_TOP = 0
GAME_WINDOW_WIDTH = 781
GAME_WINDOW_HEIGHT = 822

BUTTONS = {
    "恐龙仓库": (210, 49),
    "备注搜索框": (884, 348),
    "取坐标": (798, 397),
    "创建恐龙": (119, 48),
    "暴君龙": (357, 871),
    "开始游戏": (827, 947),
    "补胃": (167, 391),
    "是": (511, 558),
    "存储恐龙": (484, 551),
    "存储并退出": (525, 477),
    "超级进化": (475, 525),
    "进化": (508, 560)
}

WATER_HINT_REGION = (418, 945, 546 - 418, 980 - 945)

STAGE_TIMES = {
    "幼年→少年": 321,
    "少年→成年": 440,
    "成年→远古": 735,
    "远古→灾厄": 3850,
    "灾厄养满": 5430
}

LOOK_DOWN_AMOUNT = 300
LOOK_DOWN_STEPS = 20
LOOK_DOWN_DELAY = 0.008

CLICK_DELAY = 0.5
LOAD_DELAY = 10
KEY_PRESS_DURATION = 0.1
FIND_WATER_TIMEOUT = 60

WATER_HINT_TEMPLATE = cv2.imread("water_hint.png", 0)
TEMPLATE_THRESHOLD = 0.4

KEY_W = 0x57
KEY_A = 0x41
KEY_S = 0x53
KEY_D = 0x44
KEY_E = 0x45
KEY_C = 0x43
KEY_ESC = 0x1B
ALL_MOVE_KEYS = [KEY_W, KEY_A, KEY_S, KEY_D, KEY_E]


# ====================== 主应用类 ======================
class DragonRaiserApp:
    def __init__(self, root):
        self.root = root
        self.root.title("龙岛异兽全自动养龙脚本 V3.7 防检测版")
        self.root.geometry("480x340")
        self.root.resizable(False, False)

        self.running = False
        self.thread = None
        self.round_count = 0

        # 人类化点击计数器
        self.click_count = 0
        self.miss_click_threshold = random.randint(10, 20)

        # 配置变量
        self.countdown_var = tk.StringVar(value="0")
        self.stage_var = tk.StringVar(value="3")
        self.direction_var = tk.StringVar(value="W")

        self.log_file = "dragon_script.log"
        self._init_log_file()

        keyboard.add_hotkey('f12', self.toggle_script)

        self.create_widgets()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def _init_log_file(self):
        with open(self.log_file, "a", encoding="utf-8") as f:
            f.write(f"\n{'='*60}\n")
            f.write(f"脚本启动时间: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"{'='*60}\n")

    def create_widgets(self):
        main_frame = ttk.Frame(self.root, padding="20 20 20 20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        ttk.Label(main_frame, text="存回残龙倒计时（秒，0跳过）：").grid(row=0, column=0, sticky=tk.W, pady=5)
        ttk.Entry(main_frame, textvariable=self.countdown_var, width=15).grid(row=0, column=1, sticky=tk.W, pady=5)

        ttk.Label(main_frame, text="目标阶段序号：").grid(row=1, column=0, sticky=tk.W, pady=5)
        stage_frame = ttk.Frame(main_frame)
        stage_frame.grid(row=1, column=1, sticky=tk.W, pady=5)
        ttk.Entry(stage_frame, textvariable=self.stage_var, width=15).pack(side=tk.LEFT)
        ttk.Label(stage_frame, text="  1=远古 2=灾厄 3=灾厄满", foreground="gray").pack(side=tk.LEFT)

        ttk.Label(main_frame, text="找水移动方向：").grid(row=2, column=0, sticky=tk.W, pady=5)
        dir_frame = ttk.Frame(main_frame)
        dir_frame.grid(row=2, column=1, sticky=tk.W, pady=5)
        ttk.Radiobutton(dir_frame, text="W 前", variable=self.direction_var, value="W").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(dir_frame, text="A 左", variable=self.direction_var, value="A").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(dir_frame, text="S 后", variable=self.direction_var, value="S").pack(side=tk.LEFT, padx=3)
        ttk.Radiobutton(dir_frame, text="D 右", variable=self.direction_var, value="D").pack(side=tk.LEFT, padx=3)

        button_frame = ttk.Frame(main_frame)
        button_frame.grid(row=3, column=0, columnspan=2, pady=15)
        self.control_btn = ttk.Button(button_frame, text="开始运行", command=self.toggle_script, width=20)
        self.control_btn.pack()

        self.status_label = ttk.Label(main_frame, text="已完成轮次：0", foreground="blue")
        self.status_label.grid(row=4, column=0, columnspan=2, pady=2)

        ttk.Label(main_frame, text="运行日志：").grid(row=5, column=0, sticky=tk.W, pady=5)
        self.log_text = tk.Text(main_frame, height=6, width=55, state=tk.DISABLED)
        self.log_text.grid(row=6, column=0, columnspan=2, sticky=tk.NSEW)

        scrollbar = ttk.Scrollbar(main_frame, command=self.log_text.yview)
        scrollbar.grid(row=6, column=2, sticky=tk.NS)
        self.log_text.config(yscrollcommand=scrollbar.set)

        ttk.Label(main_frame, text="提示：按F12键可一键开始/暂停脚本", foreground="red").grid(row=7, column=0, columnspan=2, pady=8)

    def log(self, message, level="INFO"):
        log_line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] [{level}] {message}"
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(log_line + "\n")
        except:
            pass

        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, log_line + "\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def log_error(self, message):
        self.log(message, level="ERROR")
        error_stack = traceback.format_exc()
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(error_stack + "\n")
        except:
            pass

    def validate_input(self):
        try:
            countdown = int(self.countdown_var.get())
            stage = int(self.stage_var.get())
            if countdown < 0:
                messagebox.showerror("输入错误", "倒计时必须是非负整数！")
                return False
            if not (1 <= stage <= 3):
                messagebox.showerror("输入错误", "目标阶段必须是1-3之间的数字！")
                return False
            return True
        except ValueError:
            messagebox.showerror("输入错误", "请输入有效的数字！")
            return False

    def toggle_script(self):
        if self.running:
            self.stop_script()
        else:
            if not self.validate_input():
                return
            self.start_script()

    def start_script(self):
        self.running = True
        self.round_count = 0
        self.click_count = 0
        self.miss_click_threshold = random.randint(10, 20)
        self.status_label.config(text=f"已完成轮次：{self.round_count}")
        self.control_btn.config(text="暂停运行")
        self.log("脚本启动，开始执行任务")
        self.thread = threading.Thread(target=self.main_loop, daemon=True)
        self.thread.start()

    def _release_all_keys(self):
        for key in ALL_MOVE_KEYS:
            try:
                win32api.keybd_event(key, 0, win32con.KEYEVENTF_KEYUP, 0)
            except:
                pass

    def stop_script(self):
        self.running = False
        self._release_all_keys()
        self.control_btn.config(text="重新运行")
        self.log("脚本已暂停，点击按钮可重新运行")

    def on_closing(self):
        if self.running:
            if messagebox.askokcancel("退出", "脚本正在运行，确定要退出吗？"):
                self.running = False
                self._release_all_keys()
                self.root.destroy()
        else:
            self.root.destroy()

    # ====================== 人类化点击核心函数 ======================
    def normal_random(self, mean, std_dev):
        """正态分布随机数，比均匀分布更接近人类操作节奏"""
        return max(0, random.normalvariate(mean, std_dev))

    def move_mouse_bezier(self, end_x, end_y, duration=0.2):
        """二次贝塞尔曲线鼠标移动，模拟人类加速-减速的自然轨迹"""
        start_x, start_y = pyautogui.position()
        steps = int(duration * 60)
        if steps <= 0:
            pyautogui.moveTo(end_x, end_y, duration=0)
            return

        # 随机控制点，模拟手部自然偏移
        control_x = (start_x + end_x) / 2 + random.randint(-15, 15)
        control_y = (start_y + end_y) / 2 + random.randint(-8, 8)

        for i in range(steps):
            if not self.running:
                return
            t = i / steps
            # 二次贝塞尔曲线公式
            x = (1-t)**2 * start_x + 2*t*(1-t)*control_x + t**2 * end_x
            y = (1-t)**2 * start_y + 2*t*(1-t)*control_y + t**2 * end_y
            pyautogui.moveTo(int(x), int(y), duration=0)
            time.sleep(duration / steps)

    # ====================== 基础工具函数（人类化加固版） ======================
    def click(self, x, y, delay=0, retry=2):
        """
        人类化点击：
        1. 贝塞尔曲线移动，非直线
        2. 坐标±4像素随机偏移，模拟手部震颤
        3. 按下时长正态分布随机（80-150ms）
        4. 点击后间隔随机
        5. 每10-20次触发一次误点击（点偏后回正）
        """
        last_error = None
        for i in range(retry + 1):
            try:
                self.click_count += 1

                # ===== 误点击机制 =====
                if self.click_count >= self.miss_click_threshold:
                    self.miss_click_threshold = self.click_count + random.randint(10, 20)
                    # 随机偏移30-50像素点偏
                    miss_x = x + random.choice([-1, 1]) * random.randint(30, 50)
                    miss_y = y + random.choice([-1, 1]) * random.randint(20, 40)
                    # 移动到错误位置点击
                    self.move_mouse_bezier(miss_x, miss_y, duration=0.15)
                    press_time = self.normal_random(100, 20) / 1000
                    pyautogui.mouseDown()
                    time.sleep(press_time)
                    pyautogui.mouseUp()
                    time.sleep(self.normal_random(150, 40) / 1000)
                    # 快速回正到正确位置
                    self.move_mouse_bezier(x, y, duration=0.1)

                # ===== 正常人类点击 =====
                # 坐标微小偏移
                actual_x = x + random.randint(-4, 4)
                actual_y = y + random.randint(-4, 4)

                # 贝塞尔曲线移动到目标
                self.move_mouse_bezier(actual_x, actual_y, duration=0.2)

                # 随机按下时长
                press_time = self.normal_random(110, 25) / 1000
                pyautogui.mouseDown(actual_x, actual_y)
                time.sleep(press_time)
                pyautogui.mouseUp(actual_x, actual_y)

                # 点击后随机间隔
                base_delay = delay if delay > 0 else self.normal_random(250, 60) / 1000
                time.sleep(base_delay)
                return True

            except Exception as e:
                last_error = e
                self.log(f"点击失败，第{i+1}次重试", level="WARN")
                time.sleep(0.3)
        self.log_error(f"点击最终失败，坐标({x},{y})：{str(last_error)}")
        return False

    def type_text(self, text, retry=2):
        for i in range(retry + 1):
            try:
                # 输入间隔随机化
                for char in text:
                    pyautogui.typewrite(char)
                    time.sleep(self.normal_random(0.1, 0.03))
                time.sleep(CLICK_DELAY)
                return True
            except Exception as e:
                self.log(f"文字输入失败，第{i+1}次重试", level="WARN")
                time.sleep(0.3)
        self.log_error(f"文字输入最终失败：{text}")
        return False

    def look_smooth_vertical(self, total_dy: int, steps=LOOK_DOWN_STEPS, delay=LOOK_DOWN_DELAY):
        dy_per_step = total_dy // steps
        for _ in range(steps):
            if not self.running:
                return
            try:
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 0, dy_per_step, 0, 0)
            except Exception as e:
                self.log_error(f"视角转动失败")
                return
            time.sleep(delay)

    def key_down(self, key_code: int):
        try:
            win32api.keybd_event(key_code, 0, 0, 0)
        except Exception as e:
            self.log_error(f"按键按下失败 键码:{key_code}")

    def key_up(self, key_code: int):
        try:
            win32api.keybd_event(key_code, 0, win32con.KEYEVENTF_KEYUP, 0)
        except Exception as e:
            self.log_error(f"按键释放失败 键码:{key_code}")

    def press_key(self, key_code: int, times=1, delay=CLICK_DELAY):
        for _ in range(times):
            if not self.running:
                return
            self.key_down(key_code)
            time.sleep(self.normal_random(KEY_PRESS_DURATION*1000, 20) / 1000)
            self.key_up(key_code)
            time.sleep(delay)

    def detect_water_hint(self):
        screenshot = None
        screenshot_gray = None
        try:
            screenshot = pyautogui.screenshot(region=WATER_HINT_REGION)
            screenshot_gray = cv2.cvtColor(np.array(screenshot), cv2.COLOR_RGB2GRAY)
            result = cv2.matchTemplate(screenshot_gray, WATER_HINT_TEMPLATE, cv2.TM_CCOEFF_NORMED)
            min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)
            return max_val >= TEMPLATE_THRESHOLD
        except Exception as e:
            self.log_error(f"检测喝水提示出错")
            return False
        finally:
            del screenshot
            del screenshot_gray

    def check_game_window(self):
        def callback(hwnd, extra):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if "龙岛异兽" in title or "Dragon Island" in title:
                    extra.append(hwnd)
            return True

        hwnd_list = []
        win32gui.EnumWindows(callback, hwnd_list)
        return len(hwnd_list) > 0

    def bring_game_to_front(self, retry=3):
        for i in range(retry):
            try:
                def callback(hwnd, extra):
                    if win32gui.IsWindowVisible(hwnd):
                        title = win32gui.GetWindowText(hwnd)
                        if "龙岛异兽" in title or "Dragon Island" in title:
                            win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)
                            time.sleep(0.05)
                            win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)
                            time.sleep(0.05)

                            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                            win32gui.SetForegroundWindow(hwnd)
                            return True
                    return False

                win32gui.EnumWindows(callback, None)
                time.sleep(1)
                return True
            except Exception as e:
                self.log(f"窗口置顶失败，第{i+1}次重试", level="WARN")
                time.sleep(1)
        self.log_error("游戏窗口置顶最终失败")
        return False

    # ====================== 业务功能函数 ======================
    def store_residual_dragon(self):
        self.log("开始执行存储残龙操作...")
        self.press_key(KEY_ESC, times=2, delay=0.5)
        time.sleep(1)

        if not self.click(*BUTTONS["存储恐龙"]):
            raise Exception("点击存储恐龙按钮失败")

        self.log("等待存储动画 31 秒...")
        for i in range(31, 0, -1):
            if not self.running:
                return
            time.sleep(1)

        if not self.click(*BUTTONS["存储并退出"]):
            raise Exception("点击存储并退出按钮失败")
        time.sleep(5)
        self.log("残龙存储完成")

    def countdown_timer(self, seconds, description="倒计时"):
        if seconds <= 0:
            return
        self.log(f"{description}开始：{seconds//60}分{seconds%60}秒")
        start_time = time.time()
        while time.time() - start_time < seconds and self.running:
            remaining = int(seconds - (time.time() - start_time))
            if remaining % 30 == 0 and remaining > 0:
                self.log(f"{description}剩余：{remaining//60}分{remaining%60}秒")
            time.sleep(1)
        self.log(f"{description}结束")

    def get_coordinates(self):
        self.log("开始执行取坐标流程...")

        if not self.click(*BUTTONS["恐龙仓库"]):
            raise Exception("点击恐龙仓库失败")
        if not self.click(*BUTTONS["备注搜索框"]):
            raise Exception("点击搜索框失败")
        if not self.type_text("+"):
            raise Exception("输入搜索文字失败")
        if not self.click(*BUTTONS["取坐标"]):
            raise Exception("点击取坐标失败")
        if not self.click(*BUTTONS["创建恐龙"]):
            raise Exception("点击创建恐龙失败")
        if not self.click(*BUTTONS["暴君龙"]):
            raise Exception("点击暴君龙失败")
        if not self.click(*BUTTONS["开始游戏"]):
            raise Exception("点击开始游戏失败")

        self.log(f"等待游戏加载 {LOAD_DELAY} 秒...")
        for i in range(LOAD_DELAY, 0, -1):
            if not self.running:
                return
            time.sleep(1)

        self.log("进入大世界，调整视角向下")
        self.look_smooth_vertical(LOOK_DOWN_AMOUNT)
        time.sleep(0.5)
        self.log("取坐标流程完成")

    def perform_water_glitch(self):
        self.log("执行卡水操作...")
        try:
            self.key_down(KEY_E)
            time.sleep(self.normal_random(1000, 150) / 1000)
            self.press_key(KEY_C)
            time.sleep(0.5)
            self.key_up(KEY_E)
            time.sleep(1)
            self.log("卡水操作完成")
            return True
        except Exception as e:
            self.log_error("卡水操作执行失败")
            self._release_all_keys()
            return False

    def find_water_and_glitch(self):
        direction_map = {
            "W": KEY_W,
            "A": KEY_A,
            "S": KEY_S,
            "D": KEY_D
        }
        move_key = direction_map[self.direction_var.get()]
        dir_name = {"W": "向前", "A": "向左", "S": "向后", "D": "向右"}[self.direction_var.get()]

        self.log(f"开始{dir_name}寻找水源，超时时间{FIND_WATER_TIMEOUT}秒")
        start_time = time.time()

        while self.running:
            if time.time() - start_time > FIND_WATER_TIMEOUT:
                self.log("找水超时，本轮终止", level="ERROR")
                return False

            if self.detect_water_hint():
                self.log("检测到喝水提示，开始卡水")
                return self.perform_water_glitch()

            self.key_down(move_key)
            time.sleep(0.5)
            self.key_up(move_key)

            try:
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 20, 0, 0, 0)
                time.sleep(0.2)
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, -40, 0, 0, 0)
                time.sleep(0.2)
                win32api.mouse_event(win32con.MOUSEEVENTF_MOVE, 20, 0, 0, 0)
                time.sleep(0.2)
            except Exception as e:
                self.log_error("视角转动失败")
                return False

        return False

    def super_evolve(self):
        self.log("执行超级进化操作...")
        self.press_key(KEY_ESC, times=2, delay=0.5)
        time.sleep(1)

        if not self.click(*BUTTONS["超级进化"]):
            raise Exception("点击超级进化按钮失败")
        time.sleep(1)
        if not self.click(*BUTTONS["进化"]):
            raise Exception("点击进化按钮失败")

        self.log("超级进化完成")

    def feed_stomach(self):
        self.log("执行补胃操作...")
        if not self.click(*BUTTONS["补胃"]):
            raise Exception("点击补胃按钮失败")
        time.sleep(1)
        if not self.click(*BUTTONS["是"]):
            raise Exception("点击确认按钮失败")
        time.sleep(2)
        self.log("补胃完成")

    def store_dragon(self):
        self.log("执行存储恐龙操作...")
        self.press_key(KEY_ESC, times=2, delay=0.5)
        time.sleep(1)

        if not self.click(*BUTTONS["存储恐龙"]):
            raise Exception("点击存储恐龙按钮失败")

        self.log("等待存储动画 31 秒...")
        for i in range(31, 0, -1):
            if not self.running:
                return
            time.sleep(1)

        if not self.click(*BUTTONS["存储并退出"]):
            raise Exception("点击存储并退出按钮失败")
        time.sleep(5)
        self.log("恐龙存储完成")

    def auto_raise_dragon(self):
        self.log("=" * 40)
        self.log(f"第 {self.round_count + 1} 轮养龙开始")
        self.log("=" * 40)

        if not self.check_game_window():
            raise Exception("未检测到游戏窗口，终止本轮")

        gc.collect()

        # 节点1：取完坐标 → 调视角 → 找水卡水
        self.get_coordinates()
        if not self.running:
            return
        if not self.find_water_and_glitch():
            raise Exception("首次找水卡水失败")

        target_stage = int(self.stage_var.get())
        target_names = ["成年→远古", "远古→灾厄", "灾厄养满"]
        target_duration = STAGE_TIMES[target_names[target_stage - 1]]
        self.log(f"\n目标阶段：{target_names[target_stage-1]}，时长：{target_duration//60}分{target_duration%60}秒")

        # 节点2：幼年→少年（普通进化）→ 调视角 → 卡水
        if target_stage >= 1:
            self.log("\n执行前置阶段：幼年→少年")
            self.countdown_timer(STAGE_TIMES["幼年→少年"], "幼年→少年 剩余时间")
            self.log("幼年→少年 阶段完成")
            self.log("普通进化，调整视角向下")
            self.look_smooth_vertical(LOOK_DOWN_AMOUNT)
            time.sleep(0.5)
            self.log("重新卡水")
            if not self.perform_water_glitch():
                raise Exception("幼年→少年后卡水失败")

        # 节点3：少年→成年（普通进化）→ 调视角 → 卡水（补全缺失步骤）
        if target_stage >= 1:
            self.log("\n执行前置阶段：少年→成年")
            self.countdown_timer(STAGE_TIMES["少年→成年"], "少年→成年 剩余时间")
            self.log("少年→成年 阶段完成")
            self.log("普通进化，调整视角向下")
            self.look_smooth_vertical(LOOK_DOWN_AMOUNT)
            time.sleep(0.5)
            self.log("重新卡水")
            if not self.perform_water_glitch():
                raise Exception("少年→成年后卡水失败")

        # 节点4：成年→远古（超级进化）→ 调视角 → 找水卡水
        if target_stage >= 2:
            self.log("\n执行阶段：成年→远古")
            self.countdown_timer(STAGE_TIMES["成年→远古"], "成年→远古 剩余时间")
            self.log("成年→远古 阶段完成")
            if target_stage == 1:
                self.log("\n✅ 已达到目标阶段1，开始存储恐龙")
                self.store_dragon()
                return

            self.super_evolve()
            if not self.running:
                return
            self.log("进化完成，调整视角向下")
            self.look_smooth_vertical(LOOK_DOWN_AMOUNT)
            time.sleep(0.5)
            if not self.find_water_and_glitch():
                raise Exception("成年→远古后找水卡水失败")

        # 节点5：远古→灾厄（超级进化）→ 调视角 → 找水卡水 → 补胃
        if target_stage >= 3:
            self.log("\n执行阶段：远古→灾厄")
            self.countdown_timer(STAGE_TIMES["远古→灾厄"], "远古→灾厄 剩余时间")
            self.log("远古→灾厄 阶段完成")
            if target_stage == 2:
                self.log("\n✅ 已达到目标阶段2，开始存储恐龙")
                self.store_dragon()
                return

            self.super_evolve()
            if not self.running:
                return
            self.log("进化完成，调整视角向下")
            self.look_smooth_vertical(LOOK_DOWN_AMOUNT)
            time.sleep(0.5)
            if not self.find_water_and_glitch():
                raise Exception("远古→灾厄后找水卡水失败")

            self.log("卡水完成，执行补胃操作")
            self.feed_stomach()

        # 目标阶段3：灾厄养满
        if target_stage == 3:
            self.log("\n执行目标阶段：灾厄养满")
            self.countdown_timer(STAGE_TIMES["灾厄养满"], "灾厄养满 剩余时间")
            self.log("灾厄养满 阶段完成")
            self.log("\n✅ 已达到目标阶段3，开始存储恐龙")
            self.store_dragon()

        self.round_count += 1
        self.status_label.config(text=f"已完成轮次：{self.round_count}")
        self.log(f"第 {self.round_count} 轮养龙完成")

    def main_loop(self):
        try:
            if not self.bring_game_to_front():
                self.log("无法找到游戏窗口，请先启动游戏", level="ERROR")
                self.stop_script()
                return

            countdown = int(self.countdown_var.get())
            if countdown > 0:
                self.countdown_timer(countdown, "存回残龙倒计时")
                if self.running:
                    self.store_residual_dragon()

            while self.running:
                try:
                    self.auto_raise_dragon()
                    if self.running:
                        self.log("\n一轮养龙完成，5秒后开始下一轮...")
                        for i in range(5, 0, -1):
                            if not self.running:
                                return
                            time.sleep(1)
                except Exception as e:
                    self.log_error(f"本轮执行异常，即将重试：{str(e)}")
                    self._release_all_keys()
                    for i in range(10, 0, -1):
                        if not self.running:
                            return
                        time.sleep(1)
                    continue

        except Exception as e:
            self.log_error(f"主循环致命错误：{str(e)}")
            self.stop_script()


# ====================== 程序入口 ======================
if __name__ == "__main__":
    if not os.path.exists("water_hint.png"):
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("文件缺失", "未找到 water_hint.png 图片\n请将截图放在exe同目录下")
        sys.exit(1)

    root = tk.Tk()
    app = DragonRaiserApp(root)
    root.mainloop()