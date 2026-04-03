import sys
import re
import os
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPlainTextEdit, QLineEdit, QPushButton, QLabel, QFileDialog, QTextEdit
)
from PySide6.QtCore import Qt, Signal, Slot
from PySide6.QtGui import QFont, QTextCharFormat, QColor, QTextCursor

class CueUpdater(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Music CUE Updater - 音乐光盘CUE更新器")
        self.setMinimumSize(900, 700)
        
        # Data
        self.current_cue_path = ""
        self.original_cue_content = ""
        self.parsed_tracks = {} # int: {artist, title}

        self.setup_ui()
        self.apply_styles()

    def setup_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)

        # Top area: Text Edits
        top_layout = QHBoxLayout()
        
        # Left side: Input list
        left_container = QVBoxLayout()
        left_label = QLabel("1. 粘贴列表信息 (音轨 歌手 - 歌名)")
        self.input_edit = QPlainTextEdit()
        self.input_edit.setPlaceholderText("在这里粘贴从网上找到的信息，例：\n01 Bertie Higgins - Casablanca\n02 Carpenters - this masquerade")
        left_container.addWidget(left_label)
        left_container.addWidget(self.input_edit)
        
        # Right side: Preview
        right_container = QVBoxLayout()
        right_label = QLabel("2. 预览合成出的 *.cue 内容")
        self.preview_edit = QPlainTextEdit()
        self.preview_edit.setReadOnly(True)
        right_container.addWidget(right_label)
        right_container.addWidget(self.preview_edit)
        
        top_layout.addLayout(left_container, 4)
        top_layout.addLayout(right_container, 6)
        main_layout.addLayout(top_layout)

        # File selection area
        file_layout = QHBoxLayout()
        self.file_path_edit = QLineEdit()
        self.file_path_edit.setReadOnly(True)
        self.file_path_edit.setPlaceholderText("暂未选择 *.cue 文件")
        
        self.browse_btn = QPushButton("浏览 (Browse)")
        self.save_btn = QPushButton("保存 (Save)")
        self.save_btn.setEnabled(False)
        
        file_layout.addWidget(self.file_path_edit)
        file_layout.addWidget(self.browse_btn)
        file_layout.addWidget(self.save_btn)
        main_layout.addLayout(file_layout)

        # Bottom area: Log window
        log_label = QLabel("系统日志")
        self.log_edit = QTextEdit()
        self.log_edit.setReadOnly(True)
        self.log_edit.setFixedHeight(120)
        main_layout.addWidget(log_label)
        main_layout.addWidget(self.log_edit)

        # Connect signals
        self.input_edit.textChanged.connect(self.process_synthesis)
        self.browse_btn.clicked.connect(self.browse_file)
        self.save_btn.clicked.connect(self.save_file)

    def apply_styles(self):
        # Font priority: LXGW WenKai Mono GB Screen, then Consolas, then monospace
        font_family = "'霞鹜文楷等宽 GB 屏幕阅读版', 'LXGW WenKai Mono GB Screen', 'Consolas', 'Courier New', monospace"
        
        self.setStyleSheet(f"""
            QMainWindow {{ background-color: #f5f6f7; }}
            QLabel {{ font-weight: bold; color: #333; margin-bottom: 5px; font-size: 13px; }}
            QPlainTextEdit, QTextEdit, QLineEdit {{ 
                background-color: white; 
                border: 1px solid #dcdfe6; 
                border-radius: 4px; 
                padding: 8px;
                font-family: {font_family};
                font-size: 14px;
            }}
            QPushButton {{ 
                background-color: #409eff; 
                color: white; 
                border: none; 
                padding: 8px 20px; 
                border-radius: 4px;
                font-weight: bold;
            }}
            QPushButton:hover {{ background-color: #66b1ff; }}
            QPushButton:pressed {{ background-color: #3a8ee6; }}
            QPushButton:disabled {{ background-color: #c0c4cc; }}
            #save_btn {{ background-color: #67c23a; }}
            #save_btn:hover {{ background-color: #85ce61; }}
        """)
        # Specific overrides
        self.save_btn.setObjectName("save_btn")
        self.log_edit.setStyleSheet("background-color: #fafafa; border: 1px solid #eee;")

    def log(self, message, level="info"):
        cursor = self.log_edit.textCursor()
        cursor.movePosition(QTextCursor.End)
        
        format = QTextCharFormat()
        if level == "error":
            format.setForeground(QColor("#f56c6c")) # Red
        elif level == "warning":
            format.setForeground(QColor("#e6a23c")) # Orange
        elif level == "success":
            format.setForeground(QColor("#67c23a")) # Green
        else:
            format.setForeground(QColor("#909399")) # Grey/Info
        
        cursor.insertText(f"[{level.upper()}] {message}\n", format)
        self.log_edit.setTextCursor(cursor)
        self.log_edit.ensureCursorVisible()

    def browse_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "选择 CUE 文件", "", "CUE Files (*.cue);;All Files (*)"
        )
        if file_path:
            self.load_cue(file_path)

    def load_cue(self, path):
        try:
            # First try utf-8-sig (BOM), then utf-8, then gbk (common in China)
            encodings = ['utf-8-sig', 'utf-8', 'gbk', 'gb18030']
            content = None
            for enc in encodings:
                try:
                    with open(path, 'r', encoding=enc) as f:
                        content = f.read()
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is None:
                raise ValueError("无法解析文件编码 (utf-8/gbk)")

            self.original_cue_content = content
            self.current_cue_path = path
            self.file_path_edit.setText(path)
            self.save_btn.setEnabled(True)
            self.log(f"已加载 CUE 文件: {os.path.basename(path)}", "success")
            self.process_synthesis()
        except Exception as e:
            self.log(f"加载文件失败: {str(e)}", "error")

    def parse_input_list(self):
        text = self.input_edit.toPlainText()
        lines = text.splitlines()
        self.parsed_tracks = {}
        
        # Regex to match: (Track Number) (Artist Part) - (Title Part)
        # Supports both half-width "-" and full-width "－" or "—"
        pattern = re.compile(r'^(\d+)\s+(.+?)\s*[-－—]\s*(.+)$')
        
        count = 0
        for line in lines:
            line = line.strip()
            if not line: continue
            
            match = pattern.match(line)
            if match:
                track_num = int(match.group(1))
                artist = match.group(2).strip()
                title = match.group(3).strip()
                self.parsed_tracks[track_num] = {"artist": artist, "title": title}
                count += 1
            else:
                # If it's not a track line, maybe it's "CD1：" etc. - ignore quietly or log as info
                pass
        
        return count

    def process_synthesis(self):
        if not self.original_cue_content:
            # If no cue loaded, maybe we can still parse the list for status
            self.parse_input_list()
            return

        track_count = self.parse_input_list()
        
        lines = self.original_cue_content.splitlines()
        output_lines = []
        
        current_track_id = -1
        processed_tracks_in_cue = set()
        
        for line in lines:
            trimmed = line.strip()
            
            # 1. Global Performer Update
            if current_track_id == -1 and trimmed.startswith("PERFORMER "):
                output_lines.append(f'PERFORMER "群星"')
                continue
            
            # 2. Track Detection
            track_match = re.search(r'TRACK\s+(\d+)\s+AUDIO', trimmed, re.IGNORECASE)
            if track_match:
                current_track_id = int(track_match.group(1))
                output_lines.append(line) # Keep the TRACK line as is
                continue
            
            # 3. Track Fields Update
            if current_track_id != -1:
                # Check for TRACK specific fields
                if trimmed.startswith("TITLE "):
                    if current_track_id in self.parsed_tracks:
                        indent = line[:line.find("TITLE ")]
                        output_lines.append(f'{indent}TITLE "{self.parsed_tracks[current_track_id]["title"]}"')
                        processed_tracks_in_cue.add(current_track_id)
                        continue
                elif trimmed.startswith("PERFORMER "):
                    if current_track_id in self.parsed_tracks:
                        indent = line[:line.find("PERFORMER ")]
                        output_lines.append(f'{indent}PERFORMER "{self.parsed_tracks[current_track_id]["artist"]}"')
                        continue
            
            # Default: Keep original line
            output_lines.append(line)

        # Preview update
        result_text = "\n".join(output_lines)
        self.preview_edit.setPlainText(result_text)
        
        # Logging/Validation
        self.log_edit.clear()
        self.log(f"列表已提取 {track_count} 个音轨信息。", "info")
        
        mismatched = []
        for tid in self.parsed_tracks:
            if tid not in processed_tracks_in_cue:
                mismatched.append(str(tid))
        
        if mismatched:
            self.log(f"警告: 列表中的音轨 {', '.join(mismatched)} 在 CUE 文件中未找到对应 TRACK。", "warning")
        
        if track_count > 0 and not processed_tracks_in_cue:
            self.log("提示: 列表中音轨虽有，但未匹配到 CUE 文件的 TRACK (请检查编号)。", "warning")
        elif track_count > 0:
            self.log("同步预览更新成功。", "success")

    def save_file(self):
        if not self.preview_edit.toPlainText():
            return
            
        # Default filename is the current one
        default_path = self.current_cue_path if self.current_cue_path else "output.cue"
        
        save_path, _ = QFileDialog.getSaveFileName(
            self, "保存 CUE 文件", default_path, "CUE Files (*.cue);;All Files (*)"
        )
        
        if not save_path:
            return

        try:
            content = self.preview_edit.toPlainText()
            # Save as UTF-8 with BOM (utf-8-sig)
            with open(save_path, 'w', encoding='utf-8-sig') as f:
                f.write(content)
            
            self.log(f"文件已成功保存: {os.path.basename(save_path)} (UTF-8+BOM)", "success")
            # Update path if we saved to a new location
            # self.current_cue_path = save_path
            # self.file_path_edit.setText(save_path)
        except Exception as e:
            self.log(f"保存失败: {str(e)}", "error")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Optional: Force a cleaner font for UI
    # Try preferred font first
    preferred_font = "霞鹜文楷等宽 GB 屏幕阅读版"
    font = QFont(preferred_font, 10)
    # If font is not available, QFont will fallback automatically, 
    # but we can set a backup explicitly if needed.
    app.setFont(font)
    
    window = CueUpdater()
    window.show()
    sys.exit(app.exec())
