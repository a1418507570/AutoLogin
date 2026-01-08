import json
import sys
import threading
import time
from base64 import b64decode, b64encode
from pathlib import Path
from urllib.parse import urlparse

import customtkinter as ctk
import requests


def get_base_path():
    if getattr(sys, "frozen", False):  # PyInstaller frozen executable
        return Path(sys.executable).parent
    return Path(__file__).parent


def get_config_path():
    return get_base_path() / "config.json"


def get_users_path():
    return get_base_path() / "users.json"


def get_origin(url):
    parsed = urlparse(url)
    if not parsed.scheme or not parsed.netloc:
        return ""

    return f"{parsed.scheme}://{parsed.netloc}"


def is_config_valid(config):
    if not isinstance(config, dict):
        return False

    login_url = config.get("login_url")
    referer_url = config.get("referer_url")
    test_url = config.get("test_url")

    if not isinstance(login_url, str) or not login_url.strip():
        return False

    if not isinstance(referer_url, str) or not referer_url.strip():
        return False

    if not isinstance(test_url, str) or not test_url.strip():
        return False

    return True


def load_config():
    config_path = get_config_path()
    if not config_path.exists():
        return None

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
    except Exception:
        return None

    if not is_config_valid(config):
        return None

    return config


def save_config(config):
    config_path = get_config_path()
    with open(config_path, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


def do_encrypt_rc4(src_pwd, key_timestamp):
    """RC4 encryption ported from logic_new.js"""
    src = str(src_pwd).strip()
    key_str = str(key_timestamp)
    key = [0] * 256
    sbox = list(range(256))
    output = []

    plen = len(key_str)
    for i in range(256):
        key[i] = ord(key_str[i % plen])

    j = 0
    for i in range(256):
        j = (j + sbox[i] + key[i]) % 256
        sbox[i], sbox[j] = sbox[j], sbox[i]

    a, b = 0, 0
    for char in src:
        a = (a + 1) % 256
        b = (b + sbox[a]) % 256
        sbox[a], sbox[b] = sbox[b], sbox[a]
        c = (sbox[a] + sbox[b]) % 256
        cipher_val = ord(char) ^ sbox[c]
        output.append(f"{cipher_val:02x}")

    return "".join(output)


def encode_password_b64(password):
    token = b64encode(password.encode("utf-8")).decode("ascii")
    return f"b64:{token}"


def decode_password_b64(value):
    if not isinstance(value, str):
        return ""

    if not value.startswith("b64:"):
        return value

    token = value[4:]
    try:
        return b64decode(token.encode("ascii")).decode("utf-8")
    except Exception:
        return ""


class LoginApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("AC Portal AutoLogin")
        self.geometry("420x620")
        self.resizable(False, False)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.config = load_config() or {}

        self.user_data = {}
        self.settings = {
            "last_user": "",
            "auto_login": False,
            "save_password": True,
        }

        self._load_data()
        self._build_ui()

        if self._ui_mode == "login":
            self._init_state()
            self.after(500, self._check_auto_login)

    def _build_ui(self):
        self._ui_mode = "config" if not is_config_valid(self.config) else "login"

        self.grid_columnconfigure(0, weight=1)

        main_frame = ctk.CTkFrame(self, corner_radius=12)
        main_frame.grid(row=0, column=0, padx=20, pady=20, sticky="nsew")
        main_frame.grid_columnconfigure(0, weight=1)

        title_text = (
            "AC Portal AutoLogin" if self._ui_mode == "login" else "首次运行配置"
        )
        title = ctk.CTkLabel(
            main_frame,
            text=title_text,
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title.grid(row=0, column=0, padx=20, pady=(20, 10), sticky="w")

        if self._ui_mode == "config":
            login_url_label = ctk.CTkLabel(main_frame, text="login_url")
            login_url_label.grid(row=1, column=0, padx=20, pady=(10, 0), sticky="w")

            self.login_url_entry = ctk.CTkEntry(main_frame)
            self.login_url_entry.grid(
                row=2, column=0, padx=20, pady=(6, 12), sticky="ew"
            )

            referer_url_label = ctk.CTkLabel(main_frame, text="referer_url")
            referer_url_label.grid(row=3, column=0, padx=20, pady=(0, 0), sticky="w")

            self.referer_url_entry = ctk.CTkEntry(main_frame)
            self.referer_url_entry.grid(
                row=4, column=0, padx=20, pady=(6, 12), sticky="ew"
            )

            test_url_label = ctk.CTkLabel(main_frame, text="test_url")
            test_url_label.grid(row=5, column=0, padx=20, pady=(0, 0), sticky="w")

            self.test_url_entry = ctk.CTkEntry(main_frame)
            self.test_url_entry.grid(
                row=6, column=0, padx=20, pady=(6, 12), sticky="ew"
            )

            self.login_url_entry.insert(0, self.config.get("login_url", ""))
            self.referer_url_entry.insert(0, self.config.get("referer_url", ""))
            self.test_url_entry.insert(0, self.config.get("test_url", ""))

            save_btn = ctk.CTkButton(
                main_frame,
                text="保存配置",
                command=self._on_save_config,
            )
            save_btn.grid(row=7, column=0, padx=20, pady=(6, 12), sticky="ew")

            self.status_label = ctk.CTkLabel(
                main_frame,
                text="请填写 config.json 所需字段",
                text_color="yellow",
                anchor="w",
            )
            self.status_label.grid(row=8, column=0, padx=20, pady=(0, 8), sticky="ew")

            log_label = ctk.CTkLabel(main_frame, text="日志")
            log_label.grid(row=9, column=0, padx=20, pady=(8, 0), sticky="w")

            self.log_text = ctk.CTkTextbox(main_frame, height=240)
            self.log_text.grid(row=10, column=0, padx=20, pady=(6, 20), sticky="nsew")
            self.log_text.configure(state="disabled")

            return

        user_label = ctk.CTkLabel(main_frame, text="用户名")
        user_label.grid(row=1, column=0, padx=20, pady=(10, 0), sticky="w")

        self.user_combo = ctk.CTkComboBox(
            main_frame,
            values=list(self.user_data.keys()),
            command=self._on_user_select,
        )
        self.user_combo.grid(row=2, column=0, padx=20, pady=(6, 12), sticky="ew")

        pass_label = ctk.CTkLabel(main_frame, text="密码")
        pass_label.grid(row=3, column=0, padx=20, pady=(0, 0), sticky="w")

        self.pass_entry = ctk.CTkEntry(main_frame, show="*")
        self.pass_entry.grid(row=4, column=0, padx=20, pady=(6, 12), sticky="ew")

        self.save_var = ctk.BooleanVar(value=True)
        self.auto_login_var = ctk.BooleanVar(value=False)

        options_frame = ctk.CTkFrame(main_frame, fg_color="transparent")
        options_frame.grid(row=5, column=0, padx=20, pady=(0, 10), sticky="ew")
        options_frame.grid_columnconfigure(0, weight=1)
        options_frame.grid_columnconfigure(1, weight=1)

        save_checkbox = ctk.CTkCheckBox(
            options_frame,
            text="保存密码",
            variable=self.save_var,
        )
        save_checkbox.grid(row=0, column=0, sticky="w")

        auto_checkbox = ctk.CTkCheckBox(
            options_frame,
            text="自动登录",
            variable=self.auto_login_var,
            command=self._on_auto_login_toggle,
        )
        auto_checkbox.grid(row=0, column=1, sticky="e")

        self.login_btn = ctk.CTkButton(
            main_frame,
            text="立即登录",
            command=self._on_login_click,
        )
        self.login_btn.grid(row=6, column=0, padx=20, pady=(6, 12), sticky="ew")

        self.status_label = ctk.CTkLabel(
            main_frame,
            text="",
            text_color="yellow",
            anchor="w",
        )
        self.status_label.grid(row=7, column=0, padx=20, pady=(0, 8), sticky="ew")

        log_label = ctk.CTkLabel(main_frame, text="日志")
        log_label.grid(row=8, column=0, padx=20, pady=(8, 0), sticky="w")

        self.log_text = ctk.CTkTextbox(main_frame, height=220)
        self.log_text.grid(row=9, column=0, padx=20, pady=(6, 20), sticky="nsew")
        self.log_text.configure(state="disabled")

    def _set_status(self, text, color):
        def apply():
            self.status_label.configure(text=text, text_color=color)

        if threading.current_thread() is threading.main_thread():
            apply()
        else:
            self.after(0, apply)

    def _log(self, message):
        def apply():
            self.log_text.configure(state="normal")
            self.log_text.insert("end", f"{message}\n")
            self.log_text.see("end")
            self.log_text.configure(state="disabled")

        if threading.current_thread() is threading.main_thread():
            apply()
        else:
            self.after(0, apply)

    def _init_state(self):
        self.save_var.set(self.settings.get("save_password", True))
        self.auto_login_var.set(self.settings.get("auto_login", False))

        last_user = self.settings.get("last_user", "")
        if last_user and last_user in self.user_data:
            self.user_combo.set(last_user)
            self.pass_entry.delete(0, "end")
            if self.user_data[last_user]:
                self.pass_entry.insert(0, self.user_data[last_user])
        elif self.user_data:
            first_user = list(self.user_data.keys())[0]
            self.user_combo.set(first_user)
            self.pass_entry.delete(0, "end")
            if self.user_data[first_user]:
                self.pass_entry.insert(0, self.user_data[first_user])

    def _check_auto_login(self):
        if self.auto_login_var.get() and self.pass_entry.get():
            self._start_countdown(3)

    def _start_countdown(self, seconds):
        if seconds > 0:
            self.login_btn.configure(
                text=f"自动登录中... 点击取消 ({seconds})",
                fg_color="#CF3A3A",
                hover_color="#A02020",
                command=self._cancel_auto_login,
            )
            self._auto_login_job = self.after(
                1000, lambda: self._start_countdown(seconds - 1)
            )
        else:
            self._restore_login_btn()
            self._start_login_thread()

    def _cancel_auto_login(self):
        if hasattr(self, "_auto_login_job"):
            self.after_cancel(self._auto_login_job)
        self._restore_login_btn()
        self._set_status("已取消自动登录", "yellow")

    def _restore_login_btn(self):
        self.login_btn.configure(
            text="立即登录",
            fg_color=["#3B8ED0", "#1F6AA5"],
            hover_color=["#36719F", "#144870"],
            command=self._on_login_click,
        )

    def _on_login_click(self):
        self._start_login_thread()

    def _on_auto_login_toggle(self):
        if self.auto_login_var.get():
            self.save_var.set(True)

    def _on_save_config(self):
        config = {
            "login_url": self.login_url_entry.get().strip(),
            "referer_url": self.referer_url_entry.get().strip(),
            "test_url": self.test_url_entry.get().strip(),
        }

        if not is_config_valid(config):
            self._set_status("配置不完整或为空", "orange")
            return

        try:
            save_config(config)
        except Exception as e:
            self._set_status("保存失败", "red")
            self._log(f"保存 config.json 失败: {e}")
            return

        self.config = config

        self._set_status("配置已保存", "#00ff00")

        for child in list(self.winfo_children()):
            child.destroy()

        self._build_ui()
        if self._ui_mode == "login":
            self._init_state()
            self.after(500, self._check_auto_login)

    def _load_data(self):
        users_path = get_users_path()
        if not users_path.exists():
            return

        try:
            with open(users_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
        except Exception:
            return

        if isinstance(raw, dict) and raw.get("enc") == "fernet":
            self._log("检测到旧 ENC 格式 users.json")
            self._log("请删除 users.json 后重新保存")
            return

        if isinstance(raw, dict) and "users" in raw and "settings" in raw:
            raw_users = raw.get("users", {})
            if isinstance(raw_users, dict):
                self.user_data = {
                    username: decode_password_b64(password)
                    for username, password in raw_users.items()
                    if isinstance(username, str)
                }

            self.settings.update(raw.get("settings", {}))
            return

        if isinstance(raw, dict):
            self.user_data = {
                username: decode_password_b64(password)
                for username, password in raw.items()
                if isinstance(username, str)
            }

    def _save_data(self):
        if self._ui_mode != "login":
            return False

        current_user = self.user_combo.get().strip()
        current_pwd = self.pass_entry.get().strip()

        self.settings["auto_login"] = self.auto_login_var.get()
        self.settings["save_password"] = self.save_var.get()
        self.settings["last_user"] = current_user

        if not self.save_var.get():
            self.user_data = {username: "" for username in self.user_data.keys()}
        elif current_user:
            self.user_data[current_user] = current_pwd

        self.user_combo.configure(values=list(self.user_data.keys()))

        save_users = {
            username: (encode_password_b64(password) if password else "")
            for username, password in self.user_data.items()
            if isinstance(username, str)
        }

        save_data = {
            "users": save_users,
            "settings": self.settings,
        }

        try:
            with open(get_users_path(), "w", encoding="utf-8") as f:
                json.dump(save_data, f, ensure_ascii=False, indent=2)
        except Exception as e:
            self._log(f"保存 users.json 失败: {e}")
            return False

        return True

    def _on_user_select(self, choice):
        if choice in self.user_data:
            self.pass_entry.delete(0, "end")
            if self.user_data[choice]:
                self.pass_entry.insert(0, self.user_data[choice])

    def _start_login_thread(self):
        if self._ui_mode != "login":
            return

        if not is_config_valid(self.config):
            self._set_status("未配置登录地址", "orange")
            return

        if not self._save_data():
            return

        t = threading.Thread(target=self._do_login, daemon=True)
        t.start()

    def _do_login(self):
        username = self.user_combo.get().strip()
        password = self.pass_entry.get().strip()
        config = self.config

        if not username or not password:
            self._set_status("请输入用户名和密码", "orange")
            return

        self.login_btn.configure(state="disabled", text="登录中...")
        self._set_status("正在登录...", "yellow")
        self._log(f"[{time.strftime('%H:%M:%S')}] 尝试登录: {username}")

        try:
            timestamp = str(int(time.time() * 1000))
            encrypted_pwd = do_encrypt_rc4(password, timestamp)

            payload = {
                "opr": "pwdLogin",
                "userName": username,
                "pwd": encrypted_pwd,
                "auth_tag": timestamp,
                "rememberPwd": "1",
            }

            headers = {
                "Accept": "*/*",
                "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36",
                "Referer": config.get("referer_url", ""),
                "Origin": get_origin(config.get("login_url", "")),
                "X-Requested-With": "XMLHttpRequest",
            }

            connect_timeout = float(config.get("connect_timeout", 5))
            read_timeout = float(config.get("read_timeout", 180))
            timeout = (connect_timeout, read_timeout)

            session = requests.Session()
            resp = session.post(
                config["login_url"],
                data=payload,
                headers=headers,
                timeout=timeout,
            )

            if resp.status_code == 200 and (
                "success" in resp.text or "location" in resp.text
            ):
                self._log(f"[{time.strftime('%H:%M:%S')}] 认证接口返回成功")
                self._set_status("验证网络连接...", "yellow")

                try:
                    baidu_resp = session.get(config["test_url"], timeout=timeout)
                    if baidu_resp.status_code == 200:
                        self._log(
                            f"[{time.strftime('%H:%M:%S')}] ✅ 登录成功！网络已连通"
                        )
                        self._set_status("✅ 登录成功！", "#00ff00")
                    else:
                        self._log(
                            f"[{time.strftime('%H:%M:%S')}] ⚠️ 百度返回: {baidu_resp.status_code}"
                        )
                        self._set_status("⚠️ 登录成功但网络异常", "orange")
                except Exception as e:
                    self._log(f"[{time.strftime('%H:%M:%S')}] ⚠️ 无法访问百度: {e}")
                    self._set_status("⚠️ 登录成功但无法验证", "orange")
            else:
                self._log(
                    f"[{time.strftime('%H:%M:%S')}] ❌ 登录失败: {resp.text[:80]}"
                )
                self._set_status("❌ 登录失败", "red")

        except requests.exceptions.ConnectTimeout:
            self._log(f"[{time.strftime('%H:%M:%S')}] ❌ 连接超时")
            self._set_status("❌ 连接超时", "red")
        except requests.exceptions.ReadTimeout:
            self._log(f"[{time.strftime('%H:%M:%S')}] ❌ 响应超时")
            self._set_status("❌ 响应超时", "red")
        except requests.exceptions.Timeout:
            self._log(f"[{time.strftime('%H:%M:%S')}] ❌ 请求超时")
            self._set_status("❌ 请求超时", "red")
        except Exception as e:
            self._log(f"[{time.strftime('%H:%M:%S')}] ❌ 错误: {e}")
            self._set_status("❌ 发生错误", "red")
        finally:
            self.login_btn.configure(state="normal")


if __name__ == "__main__":
    app = LoginApp()
    app.mainloop()
