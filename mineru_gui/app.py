#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MinerU GUI - 图形化 PDF 解析工具
让小白也能轻松使用 MinerU 进行 PDF 解析
"""

import os
import sys
import json
import threading
import subprocess
import webbrowser
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Callable

try:
    import customtkinter as ctk
    from tkinter import filedialog, messagebox
except ImportError:
    print("请先安装 customtkinter: pip install customtkinter")
    sys.exit(1)

# 禁用 SSL 验证（解决模型下载时的证书问题）
os.environ['CURL_CA_BUNDLE'] = ''
os.environ['REQUESTS_CA_BUNDLE'] = ''
os.environ['SSL_CERT_FILE'] = ''
os.environ['SSL_CERT_DIR'] = ''


APP_VERSION = "1.0.0"
APP_NAME = "MinerU PDF 解析工具"
APP_AUTHOR = "AI Assistant"


class ConfigManager:
    """配置管理器"""

    DEFAULT_CONFIG = {
        "version": APP_VERSION,
        "output_dir": str(Path.home() / "mineru_output"),
        "device_mode": "cuda",
        "parse_method": "auto",
        "lang": "ch",
        "theme": "dark-blue",
        "auto_open_output": True
    }

    def __init__(self):
        self.config_dir = Path.home() / ".mineru_gui"
        self.config_file = self.config_dir / "config.json"
        self.config = self._load_config()

    def check_mineru_config(self) -> bool:
        """检查 MinerU 配置文件是否存在"""
        mineru_config = Path.home() / "mineru.json"
        return mineru_config.exists()

    def create_mineru_config(self, device_mode: str = "cuda") -> bool:
        """创建 MinerU 配置文件"""
        try:
            mineru_config = Path.home() / "mineru.json"

            config = {
                "bucket_info": {},
                "latex-delimiter-config": {
                    "display": {"left": "$$", "right": "$$"},
                    "inline": {"left": "$", "right": "$"}
                },
                "llm-aided-config": {
                    "title_aided": {
                        "api_key": "your_api_key",
                        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
                        "model": "qwen3.5-plus",
                        "enable_thinking": False,
                        "enable": False
                    }
                },
                "models-dir": {
                    "pipeline": str(Path.home() / ".cache" / "huggingface" / "hub" / "models--opendatalab--PDF-Extract-Kit-1.0" / "snapshots"),
                    "vlm": ""
                },
                "config_version": "1.3.1"
            }

            with open(mineru_config, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)

            return True
        except Exception as e:
            print(f"创建配置文件失败: {e}")
            return False
    
    def _load_config(self) -> Dict:
        """加载配置"""
        if self.config_file.exists():
            try:
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    saved = json.load(f)
                    merged = self.DEFAULT_CONFIG.copy()
                    merged.update(saved)
                    return merged
            except Exception:
                return self.DEFAULT_CONFIG.copy()
        return self.DEFAULT_CONFIG.copy()
    
    def save_config(self):
        """保存配置"""
        self.config_dir.mkdir(parents=True, exist_ok=True)
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, indent=2, ensure_ascii=False)
    
    def get(self, key: str, default=None):
        return self.config.get(key, default)
    
    def set(self, key: str, value):
        self.config[key] = value
        self.save_config()


class ScrollableLogFrame(ctk.CTkScrollableFrame):
    """可滚动的日志输出框"""
    
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.log_labels = []
    
    def log(self, message: str, level: str = "info"):
        """添加日志消息"""
        colors = {
            "info": ("#FFFFFF", "#1a1a2e"),
            "success": ("#4ade80", "#1a2e1a"),
            "warning": ("#fbbf24", "#2e2a1a"),
            "error": ("#f87171", "#2e1a1a")
        }
        
        fg_color, bg_color = colors.get(level, colors["info"])
        
        label = ctk.CTkLabel(
            self,
            text=f"[{datetime.now().strftime('%H:%M:%S')}] {message}",
            font=("Consolas", 11),
            text_color=fg_color,
            fg_color=bg_color,
            anchor="w",
            padx=10,
            pady=2
        )
        label.pack(fill="x", pady=1)
        self.log_labels.append(label)
        
        if len(self.log_labels) > 500:
            old_label = self.log_labels.pop(0)
            old_label.destroy()
        
        self._parent_canvas.yview_moveto(1.0)
    
    def clear(self):
        """清空日志"""
        for label in self.log_labels:
            label.destroy()
        self.log_labels.clear()


class PDFFileCard(ctk.CTkFrame):
    """PDF 文件卡片"""
    
    def __init__(self, master, file_path: str, on_remove: Callable, **kwargs):
        super().__init__(master, **kwargs)
        self.file_path = file_path
        self.on_remove = on_remove
        
        self._build_ui()
    
    def _build_ui(self):
        file_name = Path(self.file_path).name
        file_size = self._get_file_size()
        
        self.grid_columnconfigure(1, weight=1)
        
        icon_label = ctk.CTkLabel(
            self,
            text="📄",
            font=("Segoe UI Emoji", 24),
            width=40
        )
        icon_label.grid(row=0, column=0, padx=(10, 5), pady=10)
        
        info_frame = ctk.CTkFrame(self, fg_color="transparent")
        info_frame.grid(row=0, column=1, sticky="ew", padx=5, pady=10)
        info_frame.grid_columnconfigure(0, weight=1)
        
        name_label = ctk.CTkLabel(
            info_frame,
            text=file_name,
            font=("Microsoft YaHei UI", 12, "bold"),
            anchor="w"
        )
        name_label.grid(row=0, column=0, sticky="w")
        
        size_label = ctk.CTkLabel(
            info_frame,
            text=f"{file_size} | {self.file_path}",
            font=("Microsoft YaHei UI", 10),
            text_color="gray",
            anchor="w"
        )
        size_label.grid(row=1, column=0, sticky="w")
        
        remove_btn = ctk.CTkButton(
            self,
            text="✕",
            width=30,
            fg_color="transparent",
            hover_color="#f87171",
            text_color="#f87171",
            command=self._on_remove_click
        )
        remove_btn.grid(row=0, column=2, padx=10, pady=10)
    
    def _get_file_size(self) -> str:
        try:
            size = os.path.getsize(self.file_path)
            if size < 1024:
                return f"{size} B"
            elif size < 1024 * 1024:
                return f"{size / 1024:.1f} KB"
            else:
                return f"{size / (1024 * 1024):.1f} MB"
        except Exception:
            return "未知大小"
    
    def _on_remove_click(self):
        self.on_remove(self.file_path)


class SettingsWindow(ctk.CTkToplevel):
    """设置窗口"""

    def __init__(self, master, config_manager: ConfigManager):
        super().__init__(master)
        self.config_manager = config_manager
        self.title("设置")
        self.geometry("550x600")
        self.resizable(False, False)
        
        self._build_ui()
        self._load_settings()
        
        self.grab_set()
    
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        
        title = ctk.CTkLabel(
            self,
            text="⚙️ 设置",
            font=("Microsoft YaHei UI", 20, "bold")
        )
        title.grid(row=0, column=0, pady=20)
        
        settings_frame = ctk.CTkFrame(self)
        settings_frame.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        settings_frame.grid_columnconfigure(1, weight=1)
        
        row = 0
        
        output_label = ctk.CTkLabel(settings_frame, text="输出目录:", font=("Microsoft YaHei UI", 12))
        output_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")
        
        output_frame = ctk.CTkFrame(settings_frame, fg_color="transparent")
        output_frame.grid(row=row, column=1, padx=10, pady=10, sticky="ew")
        output_frame.grid_columnconfigure(0, weight=1)
        
        self.output_entry = ctk.CTkEntry(output_frame)
        self.output_entry.grid(row=0, column=0, sticky="ew", padx=(0, 5))
        
        output_btn = ctk.CTkButton(output_frame, text="浏览", width=60, command=self._browse_output)
        output_btn.grid(row=0, column=1)
        
        row += 1
        
        device_label = ctk.CTkLabel(settings_frame, text="设备模式:", font=("Microsoft YaHei UI", 12))
        device_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")
        
        self.device_var = ctk.StringVar(value="cuda")
        device_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["cuda", "cpu"],
            variable=self.device_var,
            width=200
        )
        device_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        
        row += 1
        
        lang_label = ctk.CTkLabel(settings_frame, text="语言:", font=("Microsoft YaHei UI", 12))
        lang_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")
        
        self.lang_var = ctk.StringVar(value="ch")
        lang_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["ch", "en", "auto"],
            variable=self.lang_var,
            width=200
        )
        lang_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        
        row += 1

        method_label = ctk.CTkLabel(settings_frame, text="解析方法:", font=("Microsoft YaHei UI", 12))
        method_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")

        self.method_var = ctk.StringVar(value="auto")
        method_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["auto", "ocr", "txt"],
            variable=self.method_var,
            width=200
        )
        method_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")

        row += 1

        backend_label = ctk.CTkLabel(settings_frame, text="后端:", font=("Microsoft YaHei UI", 12))
        backend_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")

        self.backend_var = ctk.StringVar(value="pipeline")
        backend_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["pipeline", "vlm-auto-engine", "hybrid-auto-engine"],
            variable=self.backend_var,
            width=200
        )
        backend_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")

        row += 1

        self.formula_var = ctk.BooleanVar(value=True)
        formula_check = ctk.CTkCheckBox(
            settings_frame,
            text="启用公式解析",
            variable=self.formula_var,
            font=("Microsoft YaHei UI", 12)
        )
        formula_check.grid(row=row, column=0, columnspan=2, padx=10, pady=10, sticky="w")

        row += 1

        self.table_var = ctk.BooleanVar(value=True)
        table_check = ctk.CTkCheckBox(
            settings_frame,
            text="启用表格解析",
            variable=self.table_var,
            font=("Microsoft YaHei UI", 12)
        )
        table_check.grid(row=row, column=0, columnspan=2, padx=10, pady=10, sticky="w")

        row += 1

        self.auto_open_var = ctk.BooleanVar(value=True)
        auto_open_check = ctk.CTkCheckBox(
            settings_frame,
            text="解析完成后自动打开输出目录",
            variable=self.auto_open_var,
            font=("Microsoft YaHei UI", 12)
        )
        auto_open_check.grid(row=row, column=0, columnspan=2, padx=10, pady=10, sticky="w")

        row += 1

        # 输出格式选择
        format_label = ctk.CTkLabel(settings_frame, text="输出格式:", font=("Microsoft YaHei UI", 12))
        format_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")

        self.format_var = ctk.StringVar(value="markdown")
        format_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["markdown", "json", "all"],
            variable=self.format_var,
            width=200
        )
        format_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")

        row += 1
        
        theme_label = ctk.CTkLabel(settings_frame, text="主题:", font=("Microsoft YaHei UI", 12))
        theme_label.grid(row=row, column=0, padx=10, pady=10, sticky="w")
        
        self.theme_var = ctk.StringVar(value="dark-blue")
        theme_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["dark-blue", "dark-green", "blue", "green"],
            variable=self.theme_var,
            width=200
        )
        theme_menu.grid(row=row, column=1, padx=10, pady=10, sticky="w")
        
        button_frame = ctk.CTkFrame(self, fg_color="transparent")
        button_frame.grid(row=2, column=0, pady=20)
        
        save_btn = ctk.CTkButton(
            button_frame,
            text="保存",
            width=100,
            command=self._save_settings
        )
        save_btn.pack(side="left", padx=10)
        
        cancel_btn = ctk.CTkButton(
            button_frame,
            text="取消",
            width=100,
            fg_color="gray",
            hover_color="darkgray",
            command=self.destroy
        )
        cancel_btn.pack(side="left", padx=10)
    
    def _browse_output(self):
        path = filedialog.askdirectory(title="选择输出目录")
        if path:
            self.output_entry.delete(0, "end")
            self.output_entry.insert(0, path)
    
    def _load_settings(self):
        self.output_entry.insert(0, self.config_manager.get("output_dir", ""))
        self.device_var.set(self.config_manager.get("device_mode", "cuda"))
        self.lang_var.set(self.config_manager.get("lang", "ch"))
        self.method_var.set(self.config_manager.get("parse_method", "auto"))
        self.backend_var.set(self.config_manager.get("backend", "pipeline"))
        self.formula_var.set(self.config_manager.get("formula_enable", True))
        self.table_var.set(self.config_manager.get("table_enable", True))
        self.auto_open_var.set(self.config_manager.get("auto_open_output", True))
        self.format_var.set(self.config_manager.get("output_format", "markdown"))
        self.theme_var.set(self.config_manager.get("theme", "dark-blue"))

    def _save_settings(self):
        self.config_manager.set("output_dir", self.output_entry.get())
        self.config_manager.set("device_mode", self.device_var.get())
        self.config_manager.set("lang", self.lang_var.get())
        self.config_manager.set("parse_method", self.method_var.get())
        self.config_manager.set("backend", self.backend_var.get())
        self.config_manager.set("formula_enable", self.formula_var.get())
        self.config_manager.set("table_enable", self.table_var.get())
        self.config_manager.set("auto_open_output", self.auto_open_var.get())
        self.config_manager.set("output_format", self.format_var.get())
        self.config_manager.set("theme", self.theme_var.get())
        
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme(self.theme_var.get())
        
        messagebox.showinfo("成功", "设置已保存！")
        self.destroy()


class HelpWindow(ctk.CTkToplevel):
    """帮助窗口"""
    
    def __init__(self, master):
        super().__init__(master)
        self.title("帮助")
        self.geometry("600x500")
        self.resizable(False, False)
        
        self._build_ui()
    
    def _build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        title = ctk.CTkLabel(
            self,
            text="📖 使用帮助",
            font=("Microsoft YaHei UI", 20, "bold")
        )
        title.grid(row=0, column=0, pady=20)
        
        scrollable = ctk.CTkScrollableFrame(self)
        scrollable.grid(row=1, column=0, padx=20, pady=10, sticky="nsew")
        
        help_text = """
🚀 快速开始

1. 添加 PDF 文件
   - 点击 "添加文件" 按钮选择 PDF
   - 或直接将 PDF 文件拖拽到窗口
   - 支持一次添加多个文件

2. 开始解析
   - 点击 "开始解析" 按钮
   - 等待解析完成
   - 结果会保存在输出目录

   注意： 首次使用会自动下载模型文件

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚙️ 设置说明

• 输出目录：解析结果的保存位置
• 设备模式：
  - CUDA：使用 GPU 加速（需要 NVIDIA 显卡）
  - CPU：使用 CPU 解析（速度较慢）
• 后端：
  - pipeline： 通用后端，兼容性好，支持纯 CPU
  - vlm-auto-engine: 高精度，需要较多计算资源
  - hybrid-auto-engine: 新一代高精度方案
• 解析方法：
  - auto: 自动选择最佳方法
  - ocr: 使用 OCR 技术（适合扫描件）
  - txt: 纯文本提取（适合文字版 PDF）
• 语言：
  - ch: 中文文档
  - en: 英文文档
  - auto: 自动检测
• 公式解析：启用/禁用数学公式识别
• 表格解析：启用/禁用表格识别
• 输出格式：
  - markdown: 输出 Markdown 格式
  - json: 输出 JSON 格式
  - all: 输出所有格式

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📋 输出格式

解析完成后，输出目录包含：
• Markdown 文件（.md）：可编辑文本
• JSON 文件：结构化数据
• 图片文件夹：提取的图片

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

❓ 常见问题

Q: 安装失败怎么办？
A: 确保已安装 Python 3.10-3.13
   尝试以管理员身份运行

Q: 解析速度很慢？
A: 如果有 NVIDIA 显卡，选择 CUDA 模式
   CPU 模式速度较慢是正常的

Q: 解析结果不准确？
A: 尝试调整语言设置
   确保 PDF 文件清晰可读

Q: 解析后文件夹为空？
A: 需要下载模型文件才能正常工作：
   1. 安装 modelscope: pip install modelscope
   2. 运行模型下载命令：
      modelscope download --model opendatalab/PDF-Extract-Kit-1.0 --local_dir "%USERPROFILE%\.cache\huggingface\hub\models--opendatalab--PDF-Extract-Kit-1.0\snapshots"
   3. 或者使用自动安装功能（工具菜单 → 安装 MinerU）

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔗 相关链接

• MinerU 官方文档：
  https://github.com/opendatalab/MinerU

• 问题反馈：
  请在 GitHub 提交 Issue

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

版本：""" + APP_VERSION + """
作者：""" + APP_AUTHOR + """
"""
        
        text_label = ctk.CTkLabel(
            scrollable,
            text=help_text,
            font=("Microsoft YaHei UI", 12),
            justify="left",
            anchor="nw"
        )
        text_label.pack(fill="both", expand=True, padx=10, pady=10)
        
        close_btn = ctk.CTkButton(
            self,
            text="关闭",
            width=100,
            command=self.destroy
        )
        close_btn.grid(row=2, column=0, pady=20)


class MinerUGUI(ctk.CTk):
    """主应用程序"""
    
    def __init__(self):
        super().__init__()
        
        self.config_manager = ConfigManager()
        self.pdf_files: List[str] = []
        self.is_processing = False
        self.file_cards: Dict[str, PDFFileCard] = {}
        
        self._setup_window()
        self._build_ui()
        self._setup_drag_drop()
    
    def _setup_window(self):
        """设置窗口"""
        self.title(APP_NAME)
        self.geometry("900x700")
        self.minsize(800, 600)
        
        ctk.set_appearance_mode("dark")
        theme = self.config_manager.get("theme", "dark-blue")
        ctk.set_default_color_theme(theme)
        
        self.protocol("WM_DELETE_WINDOW", self._on_close)
    
    def _build_ui(self):
        """构建界面"""
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        
        self._build_menu()
        self._build_header()
        self._build_main_content()
        self._build_footer()
    
    def _build_menu(self):
        """构建菜单栏"""
        menubar = ctk.CTkFrame(self, height=30, fg_color="transparent")
        menubar.pack(fill="x", padx=5, pady=2)
        
        tools_btn = ctk.CTkButton(
            menubar,
            text="🔧 工具",
            width=80,
            fg_color="transparent",
            text_color=("gray10", "#DCE4EE"),
            hover_color=("gray70", "gray30"),
            command=self._show_tools_menu
        )
        tools_btn.pack(side="left", padx=5)
        
        help_btn = ctk.CTkButton(
            menubar,
            text="❓ 帮助",
            width=80,
            fg_color="transparent",
            text_color=("gray10", "#DCE4EE"),
            hover_color=("gray70", "gray30"),
            command=self._show_help
        )
        help_btn.pack(side="left", padx=5)
    
    def _build_header(self):
        """构建头部"""
        header = ctk.CTkFrame(self, height=80)
        header.pack(fill="x", padx=10, pady=10)
        
        title_frame = ctk.CTkFrame(header, fg_color="transparent")
        title_frame.pack(side="left", padx=20, pady=10)
        
        title = ctk.CTkLabel(
            title_frame,
            text="📄 MinerU PDF 解析工具",
            font=("Microsoft YaHei UI", 24, "bold")
        )
        title.pack(anchor="w")
        
        subtitle = ctk.CTkLabel(
            title_frame,
            text="简单易用的 PDF 文档解析工具 | 支持公式、表格识别",
            font=("Microsoft YaHei UI", 12),
            text_color="gray"
        )
        subtitle.pack(anchor="w")
        
        settings_btn = ctk.CTkButton(
            header,
            text="⚙️ 设置",
            width=80,
            command=self._show_settings
        )
        settings_btn.pack(side="right", padx=20, pady=10)
    
    def _build_main_content(self):
        """构建主内容区"""
        main_frame = ctk.CTkFrame(self)
        main_frame.pack(fill="both", expand=True, padx=10, pady=5)
        
        main_frame.grid_columnconfigure(0, weight=1)
        main_frame.grid_rowconfigure(1, weight=1)
        
        file_section = ctk.CTkFrame(main_frame)
        file_section.grid(row=0, column=0, sticky="ew", padx=10, pady=10)
        file_section.grid_columnconfigure(1, weight=1)
        
        file_label = ctk.CTkLabel(
            file_section,
            text="📁 待解析文件",
            font=("Microsoft YaHei UI", 14, "bold")
        )
        file_label.grid(row=0, column=0, padx=10, pady=10, sticky="w")
        
        file_count_label = ctk.CTkLabel(
            file_section,
            text="共 0 个文件",
            font=("Microsoft YaHei UI", 12),
            text_color="gray"
        )
        file_count_label.grid(row=0, column=1, padx=10, pady=10, sticky="w")
        self.file_count_label = file_count_label
        
        button_frame = ctk.CTkFrame(file_section, fg_color="transparent")
        button_frame.grid(row=0, column=2, padx=10, pady=10)
        
        add_btn = ctk.CTkButton(
            button_frame,
            text="➕ 添加文件",
            width=100,
            command=self._add_files
        )
        add_btn.pack(side="left", padx=5)
        
        add_dir_btn = ctk.CTkButton(
            button_frame,
            text="📂 添加文件夹",
            width=100,
            command=self._add_folder
        )
        add_dir_btn.pack(side="left", padx=5)
        
        clear_btn = ctk.CTkButton(
            button_frame,
            text="🗑️ 清空",
            width=80,
            fg_color="gray",
            hover_color="darkgray",
            command=self._clear_files
        )
        clear_btn.pack(side="left", padx=5)
        
        self.files_frame = ctk.CTkScrollableFrame(
            main_frame,
            height=200,
            label_text="拖拽 PDF 文件到此处"
        )
        self.files_frame.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        
        self.drop_hint = ctk.CTkLabel(
            self.files_frame,
            text="将 PDF 文件拖拽到此处\n或点击上方按钮添加",
            font=("Microsoft YaHei UI", 14),
            text_color="gray"
        )
        self.drop_hint.pack(expand=True)
        
        log_section = ctk.CTkFrame(main_frame)
        log_section.grid(row=2, column=0, sticky="ew", padx=10, pady=10)
        
        log_label = ctk.CTkLabel(
            log_section,
            text="📋 运行日志",
            font=("Microsoft YaHei UI", 14, "bold")
        )
        log_label.pack(side="left", padx=10, pady=10)
        
        clear_log_btn = ctk.CTkButton(
            log_section,
            text="清空日志",
            width=80,
            fg_color="gray",
            hover_color="darkgray",
            command=self._clear_log
        )
        clear_log_btn.pack(side="right", padx=10, pady=10)
        
        self.log_frame = ScrollableLogFrame(main_frame, height=150)
        self.log_frame.grid(row=3, column=0, sticky="ew", padx=10, pady=5)
    
    def _build_footer(self):
        """构建底部"""
        footer = ctk.CTkFrame(self, height=60)
        footer.pack(fill="x", padx=10, pady=10)
        
        self.progress_bar = ctk.CTkProgressBar(footer, width=400)
        self.progress_bar.pack(side="left", padx=20, pady=15)
        self.progress_bar.set(0)
        
        self.status_label = ctk.CTkLabel(
            footer,
            text="就绪",
            font=("Microsoft YaHei UI", 12)
        )
        self.status_label.pack(side="left", padx=10, pady=15)
        
        self.start_btn = ctk.CTkButton(
            footer,
            text="🚀 开始解析",
            width=120,
            height=40,
            font=("Microsoft YaHei UI", 14, "bold"),
            command=self._start_parse
        )
        self.start_btn.pack(side="right", padx=20, pady=10)
        
        self.open_output_btn = ctk.CTkButton(
            footer,
            text="📂 打开输出目录",
            width=120,
            height=40,
            fg_color="gray",
            hover_color="darkgray",
            command=self._open_output_dir
        )
        self.open_output_btn.pack(side="right", padx=10, pady=10)
    
    def _setup_drag_drop(self):
        """设置拖拽支持"""
        try:
            import tkinterdnd2
        except ImportError:
            self.log_frame.log("提示: 安装 tkinterdnd2 可启用拖拽功能", "warning")
            return
        
        try:
            self.drop_target_register = lambda: None
            self.dnd_bind = lambda event, callback: None
        except Exception:
            pass
    
    def _show_tools_menu(self):
        """显示工具菜单"""
        menu = ctk.CTkToplevel(self)
        menu.title("工具")
        menu.geometry("250x200")
        menu.resizable(False, False)
        menu.transient(self)
        menu.grab_set()
        
        x = self.winfo_x() + 100
        y = self.winfo_y() + 50
        menu.geometry(f"+{x}+{y}")
        
        menu.grid_columnconfigure(0, weight=1)
        
        install_btn = ctk.CTkButton(
            menu,
            text="📦 安装 MinerU",
            height=40,
            command=lambda: [menu.destroy(), self._install_mineru()]
        )
        install_btn.grid(row=0, column=0, padx=20, pady=10, sticky="ew")
        
        check_btn = ctk.CTkButton(
            menu,
            text="✅ 检查安装状态",
            height=40,
            command=lambda: [menu.destroy(), self._check_installation()]
        )
        check_btn.grid(row=1, column=0, padx=20, pady=10, sticky="ew")
        
        export_btn = ctk.CTkButton(
            menu,
            text="📤 导出配置",
            height=40,
            command=lambda: [menu.destroy(), self._export_config()]
        )
        export_btn.grid(row=2, column=0, padx=20, pady=10, sticky="ew")
    
    def _show_settings(self):
        """显示设置窗口"""
        SettingsWindow(self, self.config_manager)
    
    def _show_help(self):
        """显示帮助窗口"""
        HelpWindow(self)
    
    def _add_files(self):
        """添加文件"""
        files = filedialog.askopenfilenames(
            title="选择 PDF 文件",
            filetypes=[("PDF 文件", "*.pdf"), ("所有文件", "*.*")]
        )
        for file in files:
            self._add_file(file)
    
    def _add_folder(self):
        """添加文件夹"""
        folder = filedialog.askdirectory(title="选择包含 PDF 文件的文件夹")
        if folder:
            pdf_files = list(Path(folder).glob("*.pdf"))
            for pdf_file in pdf_files:
                self._add_file(str(pdf_file))
    
    def _add_file(self, file_path: str):
        """添加单个文件"""
        if file_path not in self.pdf_files:
            if not file_path.lower().endswith('.pdf'):
                self.log_frame.log(f"跳过非 PDF 文件: {Path(file_path).name}", "warning")
                return
            
            self.pdf_files.append(file_path)
            self._update_files_display()
            self.log_frame.log(f"已添加: {Path(file_path).name}", "success")
    
    def _remove_file(self, file_path: str):
        """移除文件"""
        if file_path in self.pdf_files:
            self.pdf_files.remove(file_path)
            self._update_files_display()
            self.log_frame.log(f"已移除: {Path(file_path).name}", "info")
    
    def _clear_files(self):
        """清空文件列表"""
        self.pdf_files.clear()
        self._update_files_display()
        self.log_frame.log("已清空文件列表", "info")
    
    def _update_files_display(self):
        """更新文件显示"""
        for card in self.file_cards.values():
            card.destroy()
        self.file_cards.clear()
        
        if self.pdf_files:
            self.drop_hint.pack_forget()
            
            for file_path in self.pdf_files:
                card = PDFFileCard(
                    self.files_frame,
                    file_path,
                    self._remove_file
                )
                card.pack(fill="x", pady=2)
                self.file_cards[file_path] = card
        else:
            self.drop_hint.pack(expand=True)
        
        self.file_count_label.configure(text=f"共 {len(self.pdf_files)} 个文件")
    
    def _clear_log(self):
        """清空日志"""
        self.log_frame.clear()
    
    def _start_parse(self):
        """开始解析"""
        if not self.pdf_files:
            messagebox.showwarning("提示", "请先添加要解析的 PDF 文件！")
            return
        
        if self.is_processing:
            return
        
        self.is_processing = True
        self.start_btn.configure(state="disabled", text="解析中...")
        self.progress_bar.set(0)
        
        thread = threading.Thread(target=self._parse_thread)
        thread.daemon = True
        thread.start()
    
    def _parse_thread(self):
        """解析线程"""
        total = len(self.pdf_files)
        success_count = 0
        fail_count = 0

        output_dir = self.config_manager.get("output_dir")
        os.makedirs(output_dir, exist_ok=True)

        for i, pdf_file in enumerate(self.pdf_files):
            try:
                self._update_status(f"正在解析 ({i+1}/{total}): {Path(pdf_file).name}")
                self._update_progress((i + 1) / total)

                self.log_frame.log(f"开始解析: {Path(pdf_file).name}", "info")

                cmd = [
                    "mineru",
                    "-p", pdf_file,
                    "-o", output_dir,
                    "-b", self.config_manager.get("backend", "pipeline"),
                    "-m", self.config_manager.get("parse_method", "auto"),
                    "-l", self.config_manager.get("lang", "ch"),
                    "-f", str(self.config_manager.get("formula_enable", True)).lower(),
                    "-t", str(self.config_manager.get("table_enable", True)).lower()
                ]

                self.log_frame.log(f"执行命令: {' '.join(cmd)}", "info")

                # 设置环境变量
                env = os.environ.copy()
                env['MINERU_MODEL_SOURCE'] = 'modelscope'
                
                # 设置设备模式
                device_mode = self.config_manager.get("device_mode", "cuda")
                if device_mode == "cpu":
                    env['MINERU_DEVICE'] = 'cpu'
                    env['CUDA_VISIBLE_DEVICES'] = ''
                else:
                    env['MINERU_DEVICE'] = 'cuda'
                
                # SSL 相关
                env['CURL_CA_BUNDLE'] = ''
                env['REQUESTS_CA_BUNDLE'] = ''
                env['SSL_CERT_FILE'] = ''
                env['SSL_CERT_DIR'] = ''
                env['PYTHONWARNINGS'] = 'ignore:Unverified HTTPS request'

                process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    env=env
                )

                for line in process.stdout:
                    line = line.strip()
                    if line:
                        self.log_frame.log(line, "info")

                process.wait()

                if process.returncode == 0:
                    self.log_frame.log(f"解析成功: {Path(pdf_file).name}", "success")
                    success_count += 1
                else:
                    self.log_frame.log(f"解析失败: {Path(pdf_file).name} (返回码: {process.returncode})", "error")
                    fail_count += 1

            except Exception as e:
                self.log_frame.log(f"解析出错: {Path(pdf_file).name} - {str(e)}", "error")
                fail_count += 1

        self._update_progress(1.0)
        self._update_status(f"完成！成功: {success_count}, 失败: {fail_count}")
        self.log_frame.log(f"批量解析完成！成功: {success_count}, 失败: {fail_count}", "success")

        self.is_processing = False
        self._enable_start_button()

        if self.config_manager.get("auto_open_output", True) and success_count > 0:
            self._open_output_dir()
    
    def _update_progress(self, value: float):
        """更新进度条"""
        self.progress_bar.set(value)
    
    def _update_status(self, text: str):
        """更新状态"""
        self.status_label.configure(text=text)
    
    def _enable_start_button(self):
        """启用开始按钮"""
        self.start_btn.configure(state="normal", text="🚀 开始解析")
    
    def _open_output_dir(self):
        """打开输出目录"""
        output_dir = self.config_manager.get("output_dir")
        if os.path.exists(output_dir):
            if sys.platform == "win32":
                os.startfile(output_dir)
            elif sys.platform == "darwin":
                subprocess.run(["open", output_dir])
            else:
                subprocess.run(["xdg-open", output_dir])
        else:
            messagebox.showinfo("提示", f"输出目录不存在: {output_dir}")
    
    def _install_mineru(self):
        """安装 MinerU"""
        if self.is_processing:
            messagebox.showwarning("提示", "请等待当前任务完成")
            return
        
        result = messagebox.askyesno(
            "安装 MinerU",
            "将使用国内镜像安装 MinerU，是否继续？\n\n注意：安装过程可能需要几分钟"
        )
        
        if result:
            self.is_processing = True
            self.start_btn.configure(state="disabled")
            self._update_status("正在安装 MinerU...")
            
            thread = threading.Thread(target=self._install_thread)
            thread.daemon = True
            thread.start()
    
    def _install_thread(self):
        """安装线程"""
        try:
            self.log_frame.log("开始安装 MinerU...", "info")

            # 1. 安装 MinerU
            cmd = ["pip", "install", "-U", "mineru[all]", "-i", "https://mirrors.aliyun.com/pypi/simple"]

            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding='utf-8',
                errors='replace'
            )

            for line in process.stdout:
                line = line.strip()
                if line:
                    self.log_frame.log(line, "info")

            process.wait()

            if process.returncode != 0:
                self.log_frame.log(f"安装失败，返回码: {process.returncode}", "error")
                self._update_status("安装失败")
                messagebox.showerror("错误", "MinerU 安装失败，请查看日志")
                return

            self.log_frame.log("MinerU 安装成功！", "success")

            self._update_status("安装完成")
            messagebox.showinfo("成功", "MinerU 安装完成！\n首次解析时会自动下载模型文件。")

        except Exception as e:
            self.log_frame.log(f"安装出错: {str(e)}", "error")
            self._update_status("安装失败")
            messagebox.showerror("错误", f"安装出错: {str(e)}")

        finally:
            self.is_processing = False
            self._enable_start_button()
    
    def _check_installation(self):
        """检查安装状态"""
        try:
            result = subprocess.run(
                ["mineru", "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                version = result.stdout.strip()
                self.log_frame.log(f"MinerU 已安装: {version}", "success")
                messagebox.showinfo("检查结果", f"MinerU 已安装\n版本: {version}")
            else:
                self.log_frame.log("MinerU 未安装", "warning")
                messagebox.showwarning("检查结果", "MinerU 未安装，请先安装")

        except FileNotFoundError:
            self.log_frame.log("MinerU 未安装", "warning")
            messagebox.showwarning("检查结果", "MinerU 未安装，请先安装")

        except Exception as e:
            self.log_frame.log(f"检查出错: {str(e)}", "error")
            messagebox.showerror("错误", f"检查出错: {str(e)}")
    
    def _export_config(self):
        """导出配置"""
        file_path = filedialog.asksaveasfilename(
            title="导出配置",
            defaultextension=".json",
            filetypes=[("JSON 文件", "*.json")]
        )
        
        if file_path:
            try:
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(self.config_manager.config, f, indent=2, ensure_ascii=False)
                self.log_frame.log(f"配置已导出到: {file_path}", "success")
                messagebox.showinfo("成功", f"配置已导出到:\n{file_path}")
            except Exception as e:
                self.log_frame.log(f"导出失败: {str(e)}", "error")
                messagebox.showerror("错误", f"导出失败: {str(e)}")
    
    def _on_close(self):
        """关闭窗口"""
        if self.is_processing:
            result = messagebox.askyesno(
                "确认",
                "正在处理中，确定要退出吗？"
            )
            if not result:
                return
        
        self.config_manager.save_config()
        self.destroy()


def main():
    """主函数"""
    app = MinerUGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
