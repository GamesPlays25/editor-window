import tkinter as tk
from tkinter import messagebox, filedialog
import colorsys
import subprocess
import sys
import json

class AdvancedVisualIDE:
    def __init__(self, root):
        self.root = root
        self.root.title("Редактор Окон")
        self.root.geometry("1100x750")
        self.root.attributes('-topmost', True)
        self.root.configure(bg="#292929")

        self.screen_w = self.root.winfo_screenwidth()
        self.screen_h = self.root.winfo_screenheight()

        self.preview_w = 640
        self.preview_h = int(640 * (self.screen_h / self.screen_w))

        self.windows_data = {}
        self.active_window_key = None
        self.window_counter = 0

        self.running_windows = []
        self.animation_jobs = {}
        self.autosave_job = None
        
        self.canvas_trail_rects = []

        self.target_x = self.screen_w // 2
        self.target_y = self.screen_h // 2
        self.target_width = 200
        self.target_height = 120

        self.show_beta_warning()
        
        self.create_widgets()
        self.add_new_window_profile()
        
        self.start_autosave_loop()

    def show_error_notification(self, title, message):
        """Показывает уведомление. На Windows — нативный toast, иначе — messagebox."""
        if sys.platform != "win32":
            print(f"[{title}] {message}")
            return

        safe_title = title.replace("'", "''")
        safe_message = message.replace("'", "''")

        powershell_cmd = (
            f"[void] [System.Reflection.Assembly]::LoadWithPartialName('System.Windows.Forms'); "
            f"$toast = New-Object System.Windows.Forms.NotifyIcon; "
            f"$toast.Icon = [System.Drawing.SystemIcons]::Information; "
            f"$toast.BalloonTipTitle = '{safe_title}'; "
            f"$toast.BalloonTipText = '{safe_message}'; "
            f"$toast.Visible = $true; "
            f"$toast.ShowBalloonTip(5000);"
        )

        try:
            subprocess.Popen(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", powershell_cmd],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
        except Exception:
            pass

    def show_beta_warning(self):
        messagebox.showinfo(
            "Внимание!", 
            "Это Бета Тест. многое может измениться."
        )

    def create_widgets(self):
        left_panel = tk.Frame(self.root, bg="#1a1a1a", width=220)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        
        tk.Label(left_panel, text="1. Профили Окон", fg="white", bg="#1a1a1a", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=5)
        
        self.listbox_profiles = tk.Listbox(left_panel, bg="#2d2d2d", fg="white", selectbackground="#007ACC", height=8, highlightthickness=0)
        self.listbox_profiles.pack(fill=tk.X, pady=5)
        self.listbox_profiles.bind("<<ListboxSelect>>", self.on_profile_select)
        
        tk.Button(left_panel, text="+ Добавить окно", command=self.add_new_window_profile, bg="#333333", fg="white").pack(fill=tk.X, pady=2)

        self.prop_frame = tk.LabelFrame(left_panel, text="Глобальные настройки", fg="#888888", bg="#1a1a1a", padx=8, pady=8)
        self.prop_frame.pack(fill=tk.X, pady=10)
        
        tk.Label(self.prop_frame, text="Задержка спавна (сек):", fg="white", bg="#1a1a1a").pack(anchor=tk.W)
        self.entry_spawn_time = tk.Entry(self.prop_frame, bg="#333333", fg="white", insertbackground="white", justify='center')
        self.entry_spawn_time.insert(0, "0.0")
        self.entry_spawn_time.pack(fill=tk.X, pady=4)
        self.entry_spawn_time.bind("<FocusOut>", self.update_spawn_delay)
        self.entry_spawn_time.bind("<Return>", self.update_spawn_delay)

        tk.Label(self.prop_frame, text="Размер кадра (Пиксели):", fg="white", bg="#1a1a1a").pack(anchor=tk.W, pady=(8, 2))
        
        size_box = tk.Frame(self.prop_frame, bg="#1a1a1a")
        size_box.pack(fill=tk.X)
        
        tk.Label(size_box, text="Ш:", fg="white", bg="#1a1a1a").pack(side=tk.LEFT)
        self.entry_kw = tk.Entry(size_box, width=6, bg="#333333", fg="white", justify='center')
        self.entry_kw.insert(0, "200")
        self.entry_kw.pack(side=tk.LEFT, padx=2)
        self.entry_kw.bind("<KeyRelease>", self.on_size_input_change)
        self.entry_kw.bind("<FocusOut>", self.validate_size_on_leave)
        
        tk.Label(size_box, text="В:", fg="white", bg="#1a1a1a").pack(side=tk.LEFT, padx=(5, 0))
        self.entry_kh = tk.Entry(size_box, width=6, bg="#333333", fg="white", justify='center')
        self.entry_kh.insert(0, "120")
        self.entry_kh.pack(side=tk.LEFT, padx=2)
        self.entry_kh.bind("<KeyRelease>", self.on_size_input_change)
        self.entry_kh.bind("<FocusOut>", self.validate_size_on_leave)

        file_frame = tk.LabelFrame(left_panel, text="Проект", fg="#888888", bg="#1a1a1a", padx=8, pady=8)
        file_frame.pack(fill=tk.X, side=tk.BOTTOM, pady=10)
        
        tk.Button(file_frame, text="Сохранить проект", command=self.save_project_dialog, bg="#005A9E", fg="white").pack(fill=tk.X, pady=2)
        tk.Button(file_frame, text="Загрузить проект", command=self.load_project_dialog, bg="#444444", fg="white").pack(fill=tk.X, pady=2)

        center_panel = tk.Frame(self.root, bg="#1e1e1e")
        center_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        tk.Label(center_panel, text=f"2. Интерактивный предпросмотр (Ваш экран: {self.screen_w}x{self.screen_h})", fg="white", bg="#1e1e1e", font=("Arial", 10, "bold")).pack(anchor=tk.W, pady=5)
        
        self.canvas_preview = tk.Canvas(center_panel, width=self.preview_w, height=self.preview_h, bg="#2d2d2d", highlightthickness=1, highlightbackground="#444444")
        self.canvas_preview.pack(anchor=tk.W)
        
        self.canvas_preview.bind("<Button-1>", self.on_canvas_click)
        self.canvas_preview.bind("<B1-Motion>", self.on_canvas_drag)
        
        self.window_box_preview = self.canvas_preview.create_rectangle(0, 0, 0, 0, fill="", outline="#00FFCC", width=2)
        self.lbl_canvas_coords = tk.Label(center_panel, text=f"Цель: Позиция({self.target_x}, {self.target_y}) Размер({self.target_width}x{self.target_height})", fg="#888888", bg="#1e1e1e")
        self.lbl_canvas_coords.pack(anchor=tk.W, pady=2)

        kf_controls = tk.Frame(center_panel, bg="#1e1e1e")
        kf_controls.pack(fill=tk.X, pady=10)
        
        tk.Label(kf_controls, text="Запуск кадра на (Секунда):", fg="white", bg="#1e1e1e").pack(side=tk.LEFT)
        self.entry_kf_time = tk.Entry(kf_controls, width=8, justify='center', bg="#333333", fg="white", insertbackground="white")
        self.entry_kf_time.insert(0, "1.0")
        self.entry_kf_time.pack(side=tk.LEFT, padx=5)

        self.move_style = tk.StringVar(value="smooth")
        tk.Radiobutton(kf_controls, text="Плавно", variable=self.move_style, value="smooth", bg="#1e1e1e", fg="white", selectcolor="#2d2d2d").pack(side=tk.LEFT, padx=5)
        tk.Radiobutton(kf_controls, text="Мгновенно", variable=self.move_style, value="instant", bg="#1e1e1e", fg="white", selectcolor="#2d2d2d").pack(side=tk.LEFT, padx=5)

        btn_box = tk.Frame(center_panel, bg="#1e1e1e")
        btn_box.pack(fill=tk.X, pady=5)
        tk.Button(btn_box, text="Добавить кадр", command=self.add_keyframe, bg="#007ACC", fg="white", font=("Arial", 10, "bold"), height=2).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0,5))
        tk.Button(btn_box, text="ЗАПУСТИТЬ СКРИПТЫ", command=self.execute_swarm, bg="#4CAF50", fg="white", font=("Arial", 11, "bold"), height=2).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        tk.Button(btn_box, text="ОЧИСТИТЬ ВСЕ ОКНА", command=self.clear_all_running_windows, bg="#ff9800", fg="black", font=("Arial", 11, "bold"), height=2).pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=(5,0))

        right_panel = tk.Frame(self.root, bg="#1e1e1e")
        right_panel.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)
        
        self.lbl_timeline_title = tk.Label(right_panel, text="Шаги анимации:", fg="white", bg="#1e1e1e", font=("Arial", 10, "bold"))
        self.lbl_timeline_title.pack(anchor=tk.W, pady=5)
        
        self.listbox_timeline = tk.Listbox(right_panel, width=35, bg="#2d2d2d", fg="white", selectbackground="#007ACC", highlightthickness=0)
        self.listbox_timeline.pack(fill=tk.BOTH, expand=True, pady=5)
        
        tk.Button(right_panel, text="Удалить шаг", command=self.delete_keyframe, bg="#f44336", fg="white").pack(fill=tk.X, pady=2)
        tk.Button(right_panel, text="Сбросить все скрипты", command=self.reset_all_scripts, bg="#777777", fg="white").pack(fill=tk.X, pady=2)

        self.redraw_canvas_elements()

    def add_new_window_profile(self):
        self.window_counter += 1
        name = f"Окно {self.window_counter}"
        
        hue = (self.window_counter * 0.38) % 1.0
        rgb = colorsys.hsv_to_rgb(hue, 0.8, 0.8)
        hex_color = f"#{int(rgb[0]*255):02x}{int(rgb[1]*255):02x}{int(rgb[2]*255):02x}"
        
        self.windows_data[name] = {
            "spawn_ms": 0,
            "color": hex_color,
            "steps": []
        }
        
        self.listbox_profiles.insert(tk.END, name)
        self.listbox_profiles.select_clear(0, tk.END)
        self.listbox_profiles.select_set(tk.END)
        self.on_profile_select(None)

    def on_profile_select(self, event):
        selected = self.listbox_profiles.curselection()
        if not selected: return
        
        self.active_window_key = self.listbox_profiles.get(selected[0])
        win_info = self.windows_data[self.active_window_key]
        
        self.prop_frame.config(text=f"Настройки: {self.active_window_key}")
        self.entry_spawn_time.delete(0, tk.END)
        self.entry_spawn_time.insert(0, str(win_info["spawn_ms"] / 1000.0))
        
        self.lbl_timeline_title.config(text=f"Шаги {self.active_window_key}:")
        self.update_timeline_display()
        self.redraw_canvas_elements()  

    def update_spawn_delay(self, event):
        if not self.active_window_key: return
        try:
            val_sec = float(self.entry_spawn_time.get())
            if val_sec < 0:
                raise ValueError("Время задержки не может быть отрицательным.")
            val_ms = int(val_sec * 1000)
            self.windows_data[self.active_window_key]["spawn_ms"] = val_ms
        except ValueError as e:
            self.show_error_notification("Ошибка ввода задержки", f"Введено неверное значение времени: {e}")

    def on_size_input_change(self, event):
        try:
            w_text = self.entry_kw.get()
            h_text = self.entry_kh.get()
            if not w_text or not h_text:
                return

            w = int(w_text)
            h = int(h_text)

            self.target_width = w
            self.target_height = h
            self.redraw_canvas_elements()
        except ValueError:
            pass

    def validate_size_on_leave(self, event):
        try:
            w = int(self.entry_kw.get())
            h = int(self.entry_kh.get())
        except ValueError:
            w = h = 0

        clamped = False
        if w < 10:
            w = max(10, self.target_width if self.target_width >= 10 else 10)
            clamped = True
        if h < 10:
            h = max(10, self.target_height if self.target_height >= 10 else 10)
            clamped = True

        if clamped:
            self.entry_kw.delete(0, tk.END)
            self.entry_kw.insert(0, str(w))
            self.entry_kh.delete(0, tk.END)
            self.entry_kh.insert(0, str(h))

        self.target_width = w
        self.target_height = h
        self.redraw_canvas_elements()

    def on_canvas_click(self, event):
        self.process_canvas_input(event.x, event.y)

    def on_canvas_drag(self, event):
        self.process_canvas_input(event.x, event.y)

    def process_canvas_input(self, cx, cy):
        self.target_x = int((cx / self.preview_w) * self.screen_w)
        self.target_y = int((cy / self.preview_h) * self.screen_h)
        
        self.target_x = max(0, min(self.screen_w, self.target_x))
        self.target_y = max(0, min(self.screen_h, self.target_y))
        
        self.redraw_canvas_elements()

    def redraw_canvas_elements(self):
        """Отрисовывает текущую цель И каскадный шлейф последних 3 шагов в редакторе"""
        for rect_id in self.canvas_trail_rects:
            self.canvas_preview.delete(rect_id)
        self.canvas_trail_rects.clear()

        if self.active_window_key and self.active_window_key in self.windows_data:
            steps = self.windows_data[self.active_window_key]["steps"]
            trail_steps = steps[-3:] if len(steps) >= 3 else steps
            
            for step in trail_steps:
                tcx = (step["x"] / self.screen_w) * self.preview_w
                tcy = (step["y"] / self.screen_h) * self.preview_h
                tcw = (step["w"] / self.screen_w) * self.preview_w
                tch = (step["h"] / self.screen_h) * self.preview_h
                
                tx1, ty1 = tcx - (tcw / 2), tcy - (tch / 2)
                tx2, ty2 = tcx + (tcw / 2), tcy + (tch / 2)

                trail_color = self.windows_data[self.active_window_key]["color"]

                rect_id = self.canvas_preview.create_rectangle(
                    tx1, ty1, tx2, ty2, 
                    fill="", outline=trail_color, width=1, dash=(4, 4)
                )
                self.canvas_trail_rects.append(rect_id)

        cx = (self.target_x / self.screen_w) * self.preview_w
        cy = (self.target_y / self.screen_h) * self.preview_h
        cw = (self.target_width / self.screen_w) * self.preview_w
        ch = (self.target_height / self.screen_h) * self.preview_h
        
        x1, y1 = cx - (cw / 2), cy - (ch / 2)
        x2, y2 = cx + (cw / 2), cy + (ch / 2)
        
        self.canvas_preview.coords(self.window_box_preview, x1, y1, x2, y2)

        self.canvas_preview.tag_raise(self.window_box_preview)
        
        self.lbl_canvas_coords.config(text=f"Цель: Позиция({self.target_x}, {self.target_y}) Размер({self.target_width}x{self.target_height})")

    def add_keyframe(self):
        if not self.active_window_key: return
        try:
            time_sec = float(self.entry_kf_time.get())
            if time_sec < 0:
                raise ValueError("Таймлайн не поддерживает отрицательное время.")
            time_ms = int(time_sec * 1000)
        except ValueError as e:
            self.show_error_notification("Ошибка добавления кадра", f"Некорректное значение секунды запуска: {e}")
            return

        if self.target_width < 10 or self.target_height < 10:
            self.show_error_notification("Операция заблокирована", "Нельзя сохранить кадр! Размер окна ниже лимита 10x10.")
            return

        step = {
            "time_ms": time_ms,
            "x": self.target_x,
            "y": self.target_y,
            "w": self.target_width,
            "h": self.target_height,
            "style": self.move_style.get()
        }

        self.windows_data[self.active_window_key]["steps"].append(step)
        self.windows_data[self.active_window_key]["steps"].sort(key=lambda item: item["time_ms"])
        
        self.entry_kf_time.delete(0, tk.END)
        self.entry_kf_time.insert(0, f"{(time_ms + 1000)/1000.0:.1f}")
        
        self.update_timeline_display()
        self.redraw_canvas_elements()  

    def delete_keyframe(self):
        if not self.active_window_key: return
        selected = self.listbox_timeline.curselection()
        if selected:
            del self.windows_data[self.active_window_key]["steps"][selected[0]]
            self.update_timeline_display()
            self.redraw_canvas_elements()

    def update_timeline_display(self):
        self.listbox_timeline.delete(0, tk.END)
        if not self.active_window_key: return
        for step in self.windows_data[self.active_window_key]["steps"]:
            sec = step["time_ms"] / 1000.0
            style_ru = "ПЛАВНО" if step['style'] == 'smooth' else "МГНОВЕННО"
            self.listbox_timeline.insert(tk.END, f"[{sec:.1f}с] Поз({step['x']},{step['y']}) Разм({step['w']}x{step['h']}) [{style_ru}]")

    def execute_swarm(self):
        active_scripts = 0
        for name, info in self.windows_data.items():
            if not info["steps"]: continue
            active_scripts += 1
            
            context = {
                "steps": list(info["steps"]),
                "spawn_ms": info["spawn_ms"],
                "color": info["color"],
                "title": f"ко мне ({name})"
            }
            self.root.after(context["spawn_ms"], lambda c=context: self.spawn_animated_element(c))
            
        if active_scripts == 0:
            self.show_error_notification("Ошибка запуска окна", "Ни у одного окна нет созданных шагов анимации!")

    def spawn_animated_element(self, ctx):
        win = tk.Toplevel(self.root)
        win.title(ctx["title"])
        win.attributes('-topmost', True)
        win.configure(bg=ctx["color"])
        
        lbl = tk.Label(win, text="Активный окн", fg="white", bg=ctx["color"], font=("Arial", 10, "bold"))
        lbl.pack(expand=True)
        
        state = {
            "x": 100.0, "y": 100.0,
            "w": max(10, ctx["steps"][0]["w"]), 
            "h": max(10, ctx["steps"][0]["h"])
        }
        
        win.geometry(f"{int(state['w'])}x{int(state['h'])}+100+100")
        self.running_windows.append(win)

        win.protocol("WM_DELETE_WINDOW", lambda w=win: self.stop_single_window(w))

        last_time = max((s["time_ms"] for s in ctx["steps"]), default=0)
        end_time = last_time + 3000  

        self.animate_loop(win, ctx["steps"], 0, state, ctx["color"], end_time)

    def animate_loop(self, window, steps, elapsed_time, state, color, end_time):
        if not window.winfo_exists():
            self.animation_jobs.pop(window, None)
            return

        if elapsed_time > end_time:
            self.animation_jobs.pop(window, None)
            return

        target_step = None
        for step in steps:
            if elapsed_time >= step["time_ms"]:
                target_step = step
            else:
                break

        if target_step:
            tw = max(10, target_step["w"])
            th = max(10, target_step["h"])
            
            tx = target_step["x"] - (tw // 2)
            ty = target_step["y"] - (th // 2)

            if target_step["style"] == "instant":
                state["x"], state["y"] = tx, ty
                state["w"], state["h"] = tw, th
            else:
                state["x"] += (tx - state["x"]) * 0.1
                state["y"] += (ty - state["y"]) * 0.1
                state["w"] += (tw - state["w"]) * 0.1
                state["h"] += (th - state["h"]) * 0.1

            final_w = max(10, int(state['w']))
            final_h = max(10, int(state['h']))
            final_x = int(state['x'])
            final_y = int(state['y'])

            window.geometry(f"{final_w}x{final_h}+{final_x}+{final_y}")

        self.animation_jobs[window] = self.root.after(
            15, self.animate_loop, window, steps, elapsed_time + 15, state, color, end_time
        )

    def stop_single_window(self, window):
        """Корректно останавливает и удаляет одно запущенное окно."""
        job = self.animation_jobs.pop(window, None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except Exception:
                pass

        if window in self.running_windows:
            self.running_windows.remove(window)

        try:
            if window.winfo_exists():
                window.destroy()
        except Exception:
            pass

    def clear_all_running_windows(self):
        closed_count = 0

        for job in list(self.animation_jobs.values()):
            try:
                self.root.after_cancel(job)
            except Exception:
                pass
        self.animation_jobs.clear()

        for win in self.running_windows:
            try:
                if win.winfo_exists():
                    win.destroy()
                    closed_count += 1
            except Exception:
                pass
        self.running_windows.clear()

        if closed_count > 0:
            self.show_error_notification("Очистка завершена", f"Успешно закрыто активных окон: {closed_count}")

    def reset_all_scripts(self):
        self.windows_data.clear()
        self.window_counter = 0
        self.active_window_key = None
        self.listbox_profiles.delete(0, tk.END)
        self.listbox_timeline.delete(0, tk.END)
        self.add_new_window_profile()
        self.show_error_notification("Сброс IDE", "Все созданные скрипты и траектории полностью стерты.")

    def save_project_dialog(self):
        file_path = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("Файлы проектов окон", "*.windaw"), ("Все файлы", "*.*")],
            title="Сохранить проект окон"
        )
        if file_path:
            self.execute_save_to_disk(file_path)
            self.show_error_notification("Успешно", "Проект успешно сохранен в файл!")

    def load_project_dialog(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("Файлы проектов окон", "*.windaw"), ("Все файлы", "*.*")],
            title="Открыть проект окон"
        )
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                
                self.windows_data = data.get("windows_data", {})
                self.window_counter = data.get("window_counter", len(self.windows_data))
                
                self.listbox_profiles.delete(0, tk.END)
                for name in self.windows_data.keys():
                    self.listbox_profiles.insert(tk.END, name)
                
                if self.windows_data:
                    self.listbox_profiles.select_set(0)
                    self.on_profile_select(None)
                else:
                    self.active_window_key = None
                    self.listbox_timeline.delete(0, tk.END)
                    
                self.show_error_notification("Успешно", "Проект успешно загружен!")
                self.redraw_canvas_elements()
            except Exception as e:
                self.show_error_notification("Ошибка загрузки", f"Не удалось прочитать проект: {e}")

    def execute_save_to_disk(self, file_path):
        payload = {
            "window_counter": self.window_counter,
            "windows_data": self.windows_data
        }
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=4)
        except Exception as e:
            print(f"[Критическая ошибка записи]: {e}")

    def start_autosave_loop(self):
        if self.windows_data:
            self.execute_save_to_disk("autosave_swarm.windaw")
        self.autosave_job = self.root.after(30000, self.start_autosave_loop)

if __name__ == "__main__":
    root = tk.Tk()
    app = AdvancedVisualIDE(root)

    def on_close():
        app.clear_all_running_windows()
        if app.autosave_job is not None:
            try:
                root.after_cancel(app.autosave_job)
            except Exception:
                pass
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()