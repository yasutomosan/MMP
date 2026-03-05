import tkinter as tk
from tkinter import filedialog, ttk
from just_playback import Playback
import time
import os
import re

# optional metadata support
try:
    from mutagen import File as MutagenFile
except ImportError:
    MutagenFile = None

class MusicPlayerPro:
    def __init__(self, root):
        self.root = root
        self.root.title("Python Music Player (Auto-Next Fixed)")
        self.root.geometry("500x650")
        self.root.configure(bg="#f0f0f0")

        self.playback = Playback()
        self.repeat_enabled = tk.BooleanVar(value=False)
        
        self.playlist = []
        self.current_index = -1
        self.was_playing = False
        self.manual_stop = False
        self.auto_next_triggered = False
        self.last_status = ""  # 再生状態の前フレーム値

        # --- UI要素 ---
        self.label = tk.Label(root, text="プレイリストを管理してください", wraplength=450, 
                              bg="#f0f0f0", font=("MS Gothic", 10), pady=10)
        self.label.pack()
        
        # 歌・作曲・作詞表示
        self.singer_label = tk.Label(root, text="歌: -", bg="#f0f0f0", font=("MS Gothic", 9))
        self.singer_label.pack()
        
        self.composer_label = tk.Label(root, text="作曲: -", bg="#f0f0f0", font=("MS Gothic", 9))
        self.composer_label.pack()
        
        self.lyricist_label = tk.Label(root, text="作詞: -", bg="#f0f0f0", font=("MS Gothic", 9))
        self.lyricist_label.pack()

        # 説明: LRCファイルの扱い
        self.info_label = tk.Label(root, text="※同じフォルダに同名の.lrcを置くと歌詞が表示されます", bg="#f0f0f0", font=("MS Gothic", 8), fg="#444444")
        self.info_label.pack()

        # 歌詞表示
        self.lyrics_label = tk.Label(root, text="歌詞なし", wraplength=450, bg="#f0f0f0", font=("MS Gothic", 12), pady=10)
        self.lyrics_label.pack()
        
        # 再生状態インジケーター
        self.status_label = tk.Label(root, text="⏹ 停止中", bg="#f0f0f0", font=("MS Gothic", 9), fg="#666666")
        self.status_label.pack()

        list_frame = tk.Frame(root)
        list_frame.pack(pady=10)
        
        self.listbox = tk.Listbox(list_frame, width=60, height=10)
        self.listbox.pack(side=tk.LEFT)
        self.listbox.bind('<Double-1>', self.play_selected)

        scrollbar = tk.Scrollbar(list_frame)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.listbox.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=self.listbox.yview)

        btn_pl_frame = tk.Frame(root, bg="#f0f0f0")
        btn_pl_frame.pack(pady=5)
        tk.Button(btn_pl_frame, text="曲を追加", command=self.add_to_playlist, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_pl_frame, text="削除", command=self.delete_selected, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_pl_frame, text="保存", command=self.save_playlist, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_pl_frame, text="読込", command=self.load_playlist, width=10).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_pl_frame, text="クリア", command=self.clear_playlist, width=10).pack(side=tk.LEFT, padx=2)

        self.progress = ttk.Progressbar(root, orient=tk.HORIZONTAL, length=400, mode='determinate')
        self.progress.pack(pady=10)
        self.progress.bind("<Button-1>", self.seek_music)

        self.time_label = tk.Label(root, text="00:00 / 00:00", bg="#f0f0f0", font=("Consolas", 10))
        self.time_label.pack()

        # 内部歌詞データ
        self.lyrics = []              # list of (time, text)
        self.current_lyric_index = -1
        self.last_pos = 0             # シーク検出用

        btn_frame = tk.Frame(root, bg="#f0f0f0")
        btn_frame.pack(pady=10)
        tk.Button(btn_frame, text="前へ", command=self.prev_track, width=8).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="再生/一時停止", command=self.toggle_pause, width=12).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="停止", command=self.stop, width=8).pack(side=tk.LEFT, padx=2)
        tk.Button(btn_frame, text="次へ", command=self.next_track, width=8).pack(side=tk.LEFT, padx=2)

        tk.Checkbutton(root, text="この曲をリピート再生", variable=self.repeat_enabled, bg="#f0f0f0").pack()

        self.volume_scale = tk.Scale(root, from_=0, to=100, orient=tk.HORIZONTAL, length=200, 
                                     bg="#f0f0f0", command=self.set_volume)
        self.volume_scale.set(50)
        self.volume_scale.pack()

        # キーボードショートカット
        self.root.bind('<space>', self.on_space_key)
        self.root.bind('<Delete>', self.on_delete_key)

        self.update_ui()

    # --- メソッド ---
    def seek_music(self, event):
        if self.playback.active:
            dur = self.playback.duration
            if dur and dur > 0:
                bar_width = self.progress.winfo_width()
                target_sec = (event.x / bar_width) * dur
                self.playback.seek(target_sec)

    def save_playlist(self):
        file_path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Playlist Text", "*.txt")])
        if file_path:
            with open(file_path, "w", encoding="utf-8") as f:
                for path in self.playlist: f.write(path + "\n")

    def load_playlist(self):
        file_path = filedialog.askopenfilename(filetypes=[("Playlist Text", "*.txt")])
        if file_path:
            self.clear_playlist()
            with open(file_path, "r", encoding="utf-8") as f:
                for line in f:
                    path = line.strip()
                    if os.path.exists(path):
                        self.playlist.append(path)
                        self.listbox.insert(tk.END, os.path.basename(path))
            if self.playlist: self.current_index = 0

    def add_to_playlist(self):
        files = filedialog.askopenfilenames(filetypes=[("Audio Files", "*.wav *.mp3")])
        for f in files:
            self.playlist.append(f)
            self.listbox.insert(tk.END, os.path.basename(f))
        if self.current_index == -1 and self.playlist: self.current_index = 0

    def clear_playlist(self):
        self.stop(); self.playlist = []; self.listbox.delete(0, tk.END); self.current_index = -1

    def delete_selected(self):
        """選択曲をプレイリストから削除"""
        selection = self.listbox.curselection()
        if not selection:
            return
        idx = selection[0]
        # 削除する曲が現在再生中なら停止
        if idx == self.current_index:
            self.stop()
            self.current_index = -1
        # インデックスを調整
        elif idx < self.current_index:
            self.current_index -= 1
        # 曲を削除
        del self.playlist[idx]
        self.listbox.delete(idx)

    def play_track(self):
        if 0 <= self.current_index < len(self.playlist):
            file_path = self.playlist[self.current_index]
            self.manual_stop = False
            self.auto_next_triggered = False
            self.playback.load_file(file_path)
            self.listbox.selection_clear(0, tk.END)
            self.listbox.selection_set(self.current_index)
            self.listbox.see(self.current_index)
            # リスト項目のハイライト（背景色変更）
            for i in range(self.listbox.size()):
                self.listbox.itemconfig(i, {'bg': 'white' if i != self.current_index else '#e0c0ff'})
            self.label.config(text=f"再生中: {os.path.basename(file_path)}")

            # LRC ファイルを読み込む
            self.lyrics = []
            self.current_lyric_index = -1
            self.last_pos = 0
            self.lyrics_label.config(text="歌詞なし")
            lrc_path = os.path.splitext(file_path)[0] + '.lrc'
            
            # メタデータの初期化
            self.singer_label.config(text="歌: -")
            self.composer_label.config(text="作曲: -")
            self.lyricist_label.config(text="作詞: -")
            
            if os.path.exists(lrc_path):
                # メタデータを抽出
                metadata = self.extract_lrc_metadata(lrc_path)
                self.singer_label.config(text=f"歌: {metadata['singer']}")
                self.composer_label.config(text=f"作曲: {metadata['composer']}")
                self.lyricist_label.config(text=f"作詞: {metadata['lyricist']}")
                
                # 歌詞を読み込む
                self.lyrics = self.parse_lrc(lrc_path)
                # 表示をクリアして最初の行を次のupdate_uiで描画させる
                self.lyrics_label.config(text="")

            # 読み込み待機を短く確実に
            for _ in range(20):
                if self.playback.duration: break
                self.root.update(); time.sleep(0.05)
            self.playback.play()

    def play_selected(self, event=None):
        selection = self.listbox.curselection()
        if selection: self.current_index = selection[0]; self.play_track()

    def next_track(self):
        if self.playlist:
            self.current_index = (self.current_index + 1) % len(self.playlist)
            self.play_track()

    def prev_track(self):
        if self.playlist:
            self.current_index = (self.current_index - 1) % len(self.playlist)
            self.play_track()

    def toggle_pause(self):
        if self.playback.active:
            if self.playback.playing: self.playback.pause()
            else: self.playback.resume()
        elif self.playlist: self.play_track()

    def on_space_key(self, event):
        """Space キー : 再生/一時停止"""
        self.toggle_pause()

    def on_delete_key(self, event):
        """Delete キー : 停止"""
        self.stop()

    def stop(self):
        self.playback.stop()
        self.progress['value'] = 0
        self.manual_stop = True
        # 明示的に再生状態フラグをクリアして誤検出を防ぐ
        self.was_playing = False
        self.auto_next_triggered = False
        self.last_pos = 0

    def set_volume(self, val):
        self.playback.set_volume(float(val) / 100)

    def format_time(self, seconds):
        if not seconds or seconds < 0: return "00:00"
        return f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"

    def parse_lrc(self, lrc_path):
        """LRC ファイルを読み込み、(秒, 歌詞) のタプルリストを返す"""
        result = []
        try:
            with open(lrc_path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    times = re.findall(r'\[(\d+):(\d+)(?:\.(\d+))?\]', line)
                    text = re.sub(r'\[.*?\]', '', line).strip()
                    for m in times:
                        minutes = int(m[0]); seconds = int(m[1]); cent = int(m[2]) if m[2] else 0
                        t = minutes * 60 + seconds + cent / 100
                        result.append((t, text))
            result.sort(key=lambda x: x[0])
        except Exception:
            pass
        return result

    def extract_lrc_metadata(self, lrc_path):
        """LRC ファイルからメタデータ（歌、作曲、作詞）を抽出"""
        metadata = {'singer': '-', 'composer': '-', 'lyricist': '-'}
        try:
            with open(lrc_path, encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line: continue
                    # [歌:...], [作曲:...], [作詞:...] の形式を抽出
                    singer_match = re.search(r'\[歌:(.+?)\]', line)
                    if singer_match:
                        metadata['singer'] = singer_match.group(1).strip()
                    
                    composer_match = re.search(r'\[作曲:(.+?)\]', line)
                    if composer_match:
                        metadata['composer'] = composer_match.group(1).strip()
                    
                    lyricist_match = re.search(r'\[作詞:(.+?)\]', line)
                    if lyricist_match:
                        metadata['lyricist'] = lyricist_match.group(1).strip()
        except Exception:
            pass
        return metadata

    def get_artist(self, file_path):
        """廃止予定：使用されていません"""
        pass

    def update_ui(self):
        """ここが最重要：リピートと自動遷移のロジックを分離"""
        try:
            # 常に現在の状態を取得
            dur = self.playback.duration
            pos = getattr(self.playback, 'curr_pos', None)
            playing = getattr(self.playback, 'playing', False)
            paused = getattr(self.playback, 'paused', False)
            active = getattr(self.playback, 'active', False)

            # 再生中または再生情報があればUIを更新
            if dur and dur > 0 and pos is not None:
                self.progress['maximum'] = dur
                self.progress['value'] = pos
                self.time_label.config(text=f"{self.format_time(pos)} / {self.format_time(dur)}")

                # 歌詞の同期更新
                if self.lyrics:
                    # シーク検出：再生位置が大きく変わった場合、正しいインデックスを検索
                    if abs(pos - self.last_pos) > 0.5:  # 0.5秒以上の差 = シーク（前後を判定）
                        # 現在位置に対応するインデックスを見つける
                        found_index = -1
                        for i, (lyric_time, _) in enumerate(self.lyrics):
                            if lyric_time <= pos:
                                found_index = i
                            else:
                                break
                        self.current_lyric_index = found_index
                    else:
                        # 次の行に進むべきか判定
                        if self.current_lyric_index + 1 < len(self.lyrics) and pos >= self.lyrics[self.current_lyric_index + 1][0]:
                            self.current_lyric_index += 1
                    
                    if 0 <= self.current_lyric_index < len(self.lyrics):
                        self.lyrics_label.config(text=self.lyrics[self.current_lyric_index][1])
                    else:
                        self.lyrics_label.config(text="")
                
                self.last_pos = pos

                # 位置ベースでの即時自動遷移（再生終了を確実に検出するため）
                if (pos >= (dur - 0.5)) and (not self.repeat_enabled.get()) and (not self.manual_stop) and (not self.auto_next_triggered):
                    # 次曲へ移動（1回だけ）
                    self.auto_next_triggered = True
                    self.next_track()

            # --- リピート判定 (ユーザーがリピート有効にしている場合) ---
            if self.repeat_enabled.get() and dur and pos is not None:
                if pos >= (dur - 0.5):
                    self.playback.seek(0)
                    self.playback.play()

            # --- 再生終了検出: playing が True -> False に遷移し、かつ一時停止中でなければ次曲へ ---
            # これにより active が False に変わるケースや curr_pos の取得が間に合わないケースも扱える
            if self.was_playing and not playing and not paused:
                # 若干の余裕を持たせて最終位置チェック
                if dur and pos is not None:
                    if pos >= (dur - 1.0):
                        # リピートが無効かつ手動停止でなければ次曲へ
                        if not self.repeat_enabled.get() and not self.manual_stop:
                            self.next_track()
                else:
                    # pos が得られない場合でも active が False なら次へ進む
                    if not active:
                        if not self.repeat_enabled.get() and not self.manual_stop:
                            self.next_track()

            # 状態更新
            self.was_playing = playing
            
            # 再生状態インジケーターを更新
            if playing:
                status_text = "▶ 再生中"
            elif paused:
                status_text = "⏸ 一時停止"
            elif active:
                status_text = "⏹ 読込中..."
            else:
                status_text = "⏹ 停止中"
            
            if status_text != self.last_status:
                self.status_label.config(text=status_text)
                self.last_status = status_text
                            
        except Exception as e:
            print(f"Update error: {e}")

        self.root.after(100, self.update_ui)

if __name__ == "__main__":
    root = tk.Tk()
    app = MusicPlayerPro(root)
    root.mainloop()