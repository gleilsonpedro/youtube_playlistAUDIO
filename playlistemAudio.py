#!/usr/bin/env python3
"""
YouTube Audio Player - Player Profissional
Sem emojis, com reprodução automática e encerramento correto
"""

import subprocess
import sys
import os
import threading
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import pyperclip
import time
import json
import random
import signal

class YouTubeAudioPlayer:
    def __init__(self, root):
        self.root = root
        self.root.title("YouTube Audio Player")
        self.root.geometry("1000x650")
        
        # Configurar tema escuro profissional
        self.root.configure(bg='#2b2b2b')
        
        # Caminho base
        if getattr(sys, 'frozen', False):
            self.base_path = os.path.dirname(sys.executable)
        else:
            self.base_path = os.path.dirname(os.path.abspath(__file__))
        
        # Variáveis do player
        self.process = None
        self.is_playing = False
        self.is_paused = False
        self.current_title = "Nenhuma faixa selecionada"
        self.current_url = ""
        self.playlist = []
        self.current_index = -1
        self.volume = 70
        self.loop_mode = "none"  # none, one, all
        self.shuffle_mode = False
        
        # Controle de reprodução
        self.stop_position_thread = False
        self.auto_next = True
        
        # Arquivo para salvar playlist
        self.playlist_file = os.path.join(self.base_path, "playlist.json")
        
        # Procurar executáveis
        self.mpv_path = self.find_mpv_net()
        self.ytdlp_path = self.find_ytdlp()
        
        # Configurar estilo
        self.setup_style()
        
        # Criar interface
        self.setup_ui()
        
        # Carregar playlist salva
        self.load_playlist()
        
        # Configurar fechamento da janela
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Mostrar informações
        self.log_system_info()
    
    def setup_style(self):
        """Configura estilo profissional"""
        style = ttk.Style()
        style.theme_use('clam')
        
        # Cores profissionais
        bg_color = '#2b2b2b'
        fg_color = '#ffffff'
        select_bg = '#404040'
        button_bg = '#3c3c3c'
        entry_bg = '#333333'
        
        # Configurar cores
        style.configure('TLabel', background=bg_color, foreground=fg_color)
        style.configure('TFrame', background=bg_color)
        style.configure('TLabelframe', background=bg_color, foreground=fg_color)
        style.configure('TLabelframe.Label', background=bg_color, foreground=fg_color)
        style.configure('TButton', background=button_bg, foreground=fg_color)
        style.configure('TEntry', fieldbackground=entry_bg, foreground=fg_color)
        style.configure('TScrollbar', background=button_bg)
        style.configure('Horizontal.TProgressbar', background='#1e90ff')
        
        # Mapear estados
        style.map('TButton',
                  background=[('active', select_bg)],
                  foreground=[('active', fg_color)])
    
    def setup_ui(self):
        """Configura a interface profissional"""
        main_frame = ttk.Frame(self.root, padding="5")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configurar grid
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=2)  # Playlist
        main_frame.columnconfigure(1, weight=3)  # Player
        main_frame.rowconfigure(1, weight=1)
        
        # ===== PLAYLIST =====
        playlist_frame = ttk.LabelFrame(main_frame, text="Playlist", padding="5")
        playlist_frame.grid(row=0, column=0, rowspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5)
        playlist_frame.columnconfigure(0, weight=1)
        playlist_frame.rowconfigure(1, weight=1)
        
        # Botões da playlist
        playlist_buttons = ttk.Frame(playlist_frame)
        playlist_buttons.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(playlist_buttons, text="Adicionar URL", 
                  command=self.add_url_dialog, width=15).grid(row=0, column=0, padx=2)
        ttk.Button(playlist_buttons, text="Importar", 
                  command=self.import_playlist, width=10).grid(row=0, column=1, padx=2)
        ttk.Button(playlist_buttons, text="Salvar", 
                  command=self.save_playlist, width=8).grid(row=0, column=2, padx=2)
        ttk.Button(playlist_buttons, text="Limpar", 
                  command=self.clear_playlist, width=8).grid(row=0, column=3, padx=2)
        
        # Lista de playlist
        list_frame = ttk.Frame(playlist_frame)
        list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        list_frame.columnconfigure(0, weight=1)
        list_frame.rowconfigure(0, weight=1)
        
        scrollbar = ttk.Scrollbar(list_frame)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        self.playlist_box = tk.Listbox(
            list_frame,
            yscrollcommand=scrollbar.set,
            selectmode=tk.SINGLE,
            font=('Consolas', 9),
            height=15,
            bg='#333333',
            fg='#ffffff',
            selectbackground='#404040',
            selectforeground='#ffffff',
            relief=tk.FLAT
        )
        self.playlist_box.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        scrollbar.config(command=self.playlist_box.yview)
        
        # Bindings
        self.playlist_box.bind('<Double-Button-1>', lambda e: self.play_selected())
        self.playlist_box.bind('<Button-3>', self.show_playlist_menu)
        
        # Menu de contexto
        self.playlist_menu = tk.Menu(self.root, tearoff=0, bg='#404040', fg='#ffffff')
        self.playlist_menu.add_command(label="Tocar", command=self.play_selected)
        self.playlist_menu.add_command(label="Subir", command=self.move_up)
        self.playlist_menu.add_command(label="Descer", command=self.move_down)
        self.playlist_menu.add_separator()
        self.playlist_menu.add_command(label="Remover", command=self.remove_selected)
        self.playlist_menu.add_command(label="Copiar URL", command=self.copy_url)
        
        # Controles da playlist
        playlist_controls = ttk.Frame(playlist_frame)
        playlist_controls.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Button(playlist_controls, text="Subir", 
                  command=self.move_up, width=8).grid(row=0, column=0, padx=2)
        ttk.Button(playlist_controls, text="Descer", 
                  command=self.move_down, width=8).grid(row=0, column=1, padx=2)
        ttk.Button(playlist_controls, text="Remover", 
                  command=self.remove_selected, width=10).grid(row=0, column=2, padx=2)
        
        # ===== PLAYER =====
        player_frame = ttk.LabelFrame(main_frame, text="Player", padding="5")
        player_frame.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=5)
        player_frame.columnconfigure(0, weight=1)
        
        # Status do MPV
        status_frame = ttk.Frame(player_frame)
        status_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=5)
        
        if self.mpv_path:
            status_text = f"MPV: OK"
            status_color = "#00ff00"
        else:
            status_text = "MPV: Não encontrado"
            status_color = "#ff4444"
        
        self.mpv_status = tk.Label(
            status_frame, 
            text=status_text,
            fg=status_color,
            bg='#2b2b2b',
            font=('Arial', 9, 'bold')
        )
        self.mpv_status.grid(row=0, column=0, sticky=tk.W)
        
        # Status do player
        self.status_label = tk.Label(
            player_frame,
            text="Parado",
            font=('Arial', 10, 'bold'),
            fg="#ffaa00",
            bg='#2b2b2b'
        )
        self.status_label.grid(row=1, column=0, sticky=tk.W, pady=5)
        
        # Música atual
        current_frame = ttk.LabelFrame(player_frame, text="Tocando Agora", padding="5")
        current_frame.grid(row=2, column=0, sticky=(tk.W, tk.E), pady=10)
        current_frame.columnconfigure(1, weight=1)
        
        tk.Label(current_frame, text="Música:", font=('Arial', 9, 'bold'),
                bg='#2b2b2b', fg='#ffffff').grid(row=0, column=0, sticky=tk.W, padx=5)
        
        self.current_title_label = tk.Label(
            current_frame, 
            text="Nenhuma faixa selecionada",
            font=('Arial', 9),
            bg='#2b2b2b',
            fg='#ffffff',
            wraplength=400
        )
        self.current_title_label.grid(row=0, column=1, sticky=tk.W, padx=5)
        
        tk.Label(current_frame, text="URL:", font=('Arial', 9, 'bold'),
                bg='#2b2b2b', fg='#ffffff').grid(row=1, column=0, sticky=tk.W, padx=5)
        
        self.current_url_label = tk.Label(
            current_frame, 
            text="",
            font=('Arial', 8),
            fg="#66ccff",
            bg='#2b2b2b',
            wraplength=400
        )
        self.current_url_label.grid(row=1, column=1, sticky=tk.W, padx=5)
        
        # Barra de progresso
        progress_frame = ttk.Frame(player_frame)
        progress_frame.grid(row=3, column=0, sticky=(tk.W, tk.E), pady=10)
        progress_frame.columnconfigure(1, weight=1)
        
        self.time_current = tk.Label(progress_frame, text="0:00", font=('Arial', 8),
                                     bg='#2b2b2b', fg='#ffffff')
        self.time_current.grid(row=0, column=0, padx=5)
        
        self.progress_bar = ttk.Progressbar(
            progress_frame, 
            orient=tk.HORIZONTAL,
            length=400,
            mode='determinate'
        )
        self.progress_bar.grid(row=0, column=1, sticky=(tk.W, tk.E), padx=5)
        
        self.time_total = tk.Label(progress_frame, text="0:00", font=('Arial', 8),
                                   bg='#2b2b2b', fg='#ffffff')
        self.time_total.grid(row=0, column=2, padx=5)
        
        # Controles
        controls_frame = ttk.Frame(player_frame)
        controls_frame.grid(row=4, column=0, pady=10)
        
        self.prev_btn = ttk.Button(controls_frame, text="Anterior", 
                                   command=self.previous, width=10)
        self.prev_btn.grid(row=0, column=0, padx=2)
        
        self.play_btn = ttk.Button(controls_frame, text="Play", 
                                   command=self.play_pause, width=8,
                                   state=tk.NORMAL if self.mpv_path else tk.DISABLED)
        self.play_btn.grid(row=0, column=1, padx=2)
        
        self.pause_btn = ttk.Button(controls_frame, text="Pause", 
                                    command=self.pause, width=8,
                                    state=tk.DISABLED)
        self.pause_btn.grid(row=0, column=2, padx=2)
        
        self.stop_btn = ttk.Button(controls_frame, text="Stop", 
                                   command=self.stop, width=8,
                                   state=tk.DISABLED)
        self.stop_btn.grid(row=0, column=3, padx=2)
        
        self.next_btn = ttk.Button(controls_frame, text="Próxima", 
                                   command=self.next, width=10)
        self.next_btn.grid(row=0, column=4, padx=2)
        
        # Controles adicionais
        extra_frame = ttk.Frame(player_frame)
        extra_frame.grid(row=5, column=0, pady=10)
        
        self.loop_btn = ttk.Button(extra_frame, text="Loop: Nenhum", 
                                   command=self.toggle_loop, width=15)
        self.loop_btn.grid(row=0, column=0, padx=5)
        
        self.shuffle_btn = ttk.Button(extra_frame, text="Aleatório: Off", 
                                      command=self.toggle_shuffle, width=15)
        self.shuffle_btn.grid(row=0, column=1, padx=5)
        
        tk.Label(extra_frame, text="Volume:", bg='#2b2b2b', fg='#ffffff').grid(row=0, column=2, padx=5)
        
        self.volume_var = tk.IntVar(value=self.volume)
        self.volume_scale = ttk.Scale(
            extra_frame,
            from_=0, to=100,
            orient=tk.HORIZONTAL,
            variable=self.volume_var,
            command=self.change_volume,
            length=100
        )
        self.volume_scale.grid(row=0, column=3, padx=5)
        
        self.volume_label = tk.Label(extra_frame, text=f"{self.volume}%", width=4,
                                     bg='#2b2b2b', fg='#ffffff')
        self.volume_label.grid(row=0, column=4, padx=5)
        
        # Entrada rápida de URL
        url_frame = ttk.LabelFrame(player_frame, text="Adicionar URL Rápido", padding="5")
        url_frame.grid(row=6, column=0, sticky=(tk.W, tk.E), pady=10)
        url_frame.columnconfigure(1, weight=1)
        
        self.url_entry = tk.Entry(url_frame, font=('Arial', 9),
                                  bg='#333333', fg='#ffffff',
                                  insertbackground='#ffffff', relief=tk.FLAT)
        self.url_entry.grid(row=0, column=0, columnspan=2, sticky=(tk.W, tk.E), padx=5, pady=5)
        
        button_frame = ttk.Frame(url_frame)
        button_frame.grid(row=1, column=0, columnspan=2)
        
        ttk.Button(button_frame, text="Colar", 
                  command=self.paste_url, width=10).grid(row=0, column=0, padx=2)
        ttk.Button(button_frame, text="Adicionar à Playlist", 
                  command=self.add_url_to_playlist, width=20).grid(row=0, column=1, padx=2)
        ttk.Button(button_frame, text="Tocar Agora", 
                  command=self.play_url_now, width=15).grid(row=0, column=2, padx=2)
        
        # Log
        log_frame = ttk.LabelFrame(main_frame, text="Log", padding="5")
        log_frame.grid(row=1, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        self.log_text = scrolledtext.ScrolledText(
            log_frame,
            height=8,
            font=('Consolas', 8),
            bg='#333333',
            fg='#cccccc',
            insertbackground='#ffffff',
            state=tk.DISABLED
        )
        self.log_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Bindings de teclado
        self.root.bind('<Control-v>', lambda e: self.paste_url())
        self.root.bind('<space>', lambda e: self.play_pause())
        self.root.bind('<Left>', lambda e: self.seek_relative(-5))
        self.root.bind('<Right>', lambda e: self.seek_relative(5))
        self.root.bind('<Up>', lambda e: self.change_volume(5))
        self.root.bind('<Down>', lambda e: self.change_volume(-5))
    
    def show_playlist_menu(self, event):
        """Menu de contexto da playlist"""
        try:
            index = self.playlist_box.nearest(event.y)
            self.playlist_box.selection_clear(0, tk.END)
            self.playlist_box.selection_set(index)
            self.playlist_menu.post(event.x_root, event.y_root)
        finally:
            self.playlist_menu.grab_release()
    
    def copy_url(self):
        """Copia URL do item selecionado"""
        selection = self.playlist_box.curselection()
        if selection:
            idx = selection[0]
            url = self.playlist[idx]['url']
            pyperclip.copy(url)
            self.log(f"URL copiada: {url[:50]}...")
    
    def find_mpv_net(self):
        """Procura pelo mpv.net"""
        possible_paths = [
            os.path.join(self.base_path, "mpv.net", "mpv.net.exe"),
            os.path.join(self.base_path, "mpv.net.exe"),
            os.path.join(self.base_path, "mpv", "mpv.net.exe"),
            os.path.join(self.base_path, "mpv.exe"),
        ]
        
        for root, dirs, files in os.walk(self.base_path):
            for file in files:
                if file.lower() in ['mpv.net.exe', 'mpv.exe']:
                    return os.path.join(root, file)
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        return None
    
    def find_ytdlp(self):
        """Procura por yt-dlp.exe"""
        possible_paths = [
            os.path.join(self.base_path, "yt-dlp.exe"),
            os.path.join(self.base_path, "mpv.net", "yt-dlp.exe"),
        ]
        
        for root, dirs, files in os.walk(self.base_path):
            if 'yt-dlp.exe' in files:
                return os.path.join(root, 'yt-dlp.exe')
        
        for path in possible_paths:
            if os.path.exists(path):
                return path
        
        return None
    
    # ===== FUNÇÕES DA PLAYLIST =====
    
    def add_url_dialog(self):
        """Diálogo para adicionar URL"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Adicionar URL")
        dialog.geometry("500x180")
        dialog.configure(bg='#2b2b2b')
        dialog.transient(self.root)
        dialog.grab_set()
        
        tk.Label(dialog, text="Cole a URL do YouTube:", font=('Arial', 10),
                bg='#2b2b2b', fg='#ffffff').pack(pady=10)
        
        url_entry = tk.Entry(dialog, font=('Arial', 10), width=60,
                            bg='#333333', fg='#ffffff',
                            insertbackground='#ffffff')
        url_entry.pack(pady=5, padx=10)
        url_entry.focus()
        
        tk.Button(dialog, text="Colar", 
                 command=lambda: url_entry.insert(0, pyperclip.paste()),
                 bg='#3c3c3c', fg='#ffffff',
                 relief=tk.FLAT).pack(pady=5)
        
        button_frame = tk.Frame(dialog, bg='#2b2b2b')
        button_frame.pack(pady=10)
        
        def add():
            url = url_entry.get().strip()
            if url and ('youtube.com' in url or 'youtu.be' in url):
                self.add_to_playlist(url)
                dialog.destroy()
            else:
                messagebox.showwarning("URL inválida", "Por favor, insira uma URL válida do YouTube")
        
        tk.Button(button_frame, text="Adicionar", command=add, width=10,
                 bg='#3c3c3c', fg='#ffffff',
                 relief=tk.FLAT).pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="Cancelar", command=dialog.destroy, width=10,
                 bg='#3c3c3c', fg='#ffffff',
                 relief=tk.FLAT).pack(side=tk.LEFT, padx=5)
    
    def add_to_playlist(self, url, title=None):
        """Adiciona URL à playlist"""
        if not title:
            if 'v=' in url:
                video_id = url.split('v=')[1].split('&')[0]
                title = f"YouTube Video ({video_id[:8]}...)"
            elif 'youtu.be/' in url:
                video_id = url.split('youtu.be/')[1].split('?')[0]
                title = f"YouTube Video ({video_id[:8]}...)"
            else:
                title = url[:50]
        
        self.playlist.append({'url': url, 'title': title})
        self.update_playlist_display()
        self.log(f"Adicionado: {title}")
        self.save_playlist()
    
    def update_playlist_display(self):
        """Atualiza exibição da playlist"""
        self.playlist_box.delete(0, tk.END)
        for i, item in enumerate(self.playlist):
            prefix = "► " if i == self.current_index else "   "
            self.playlist_box.insert(tk.END, f"{prefix}{item['title']}")
    
    def play_selected(self):
        """Toca item selecionado"""
        selection = self.playlist_box.curselection()
        if selection:
            self.current_index = selection[0]
            self.play_current()
    
    def play_current(self):
        """Toca música atual"""
        if 0 <= self.current_index < len(self.playlist):
            item = self.playlist[self.current_index]
            self.current_url = item['url']
            self.current_title = item['title']
            self.current_title_label.config(text=self.current_title)
            self.current_url_label.config(text=self.current_url[:60] + "...")
            self.play_audio(self.current_url)
            self.update_playlist_display()
    
    def move_up(self):
        """Move item para cima"""
        selection = self.playlist_box.curselection()
        if selection and selection[0] > 0:
            idx = selection[0]
            self.playlist[idx], self.playlist[idx-1] = self.playlist[idx-1], self.playlist[idx]
            if self.current_index == idx:
                self.current_index = idx-1
            elif self.current_index == idx-1:
                self.current_index = idx
            self.update_playlist_display()
            self.playlist_box.selection_set(idx-1)
            self.save_playlist()
    
    def move_down(self):
        """Move item para baixo"""
        selection = self.playlist_box.curselection()
        if selection and selection[0] < len(self.playlist)-1:
            idx = selection[0]
            self.playlist[idx], self.playlist[idx+1] = self.playlist[idx+1], self.playlist[idx]
            if self.current_index == idx:
                self.current_index = idx+1
            elif self.current_index == idx+1:
                self.current_index = idx
            self.update_playlist_display()
            self.playlist_box.selection_set(idx+1)
            self.save_playlist()
    
    def remove_selected(self):
        """Remove item selecionado"""
        selection = self.playlist_box.curselection()
        if selection:
            idx = selection[0]
            removed = self.playlist.pop(idx)
            if self.current_index == idx:
                self.stop()
                self.current_index = -1
                self.current_title_label.config(text="Nenhuma faixa selecionada")
                self.current_url_label.config(text="")
            elif self.current_index > idx:
                self.current_index -= 1
            self.update_playlist_display()
            self.log(f"Removido: {removed['title']}")
            self.save_playlist()
    
    def clear_playlist(self):
        """Limpa playlist"""
        if messagebox.askyesno("Limpar Playlist", "Tem certeza que deseja limpar toda a playlist?"):
            self.stop()
            self.playlist.clear()
            self.current_index = -1
            self.update_playlist_display()
            self.current_title_label.config(text="Nenhuma faixa selecionada")
            self.current_url_label.config(text="")
            self.log("Playlist limpa")
            self.save_playlist()
    
    def import_playlist(self):
        """Importa playlist"""
        filename = filedialog.askopenfilename(
            title="Importar Playlist",
            filetypes=[("JSON files", "*.json"), ("Text files", "*.txt")]
        )
        if filename:
            try:
                with open(filename, 'r', encoding='utf-8') as f:
                    if filename.endswith('.json'):
                        self.playlist = json.load(f)
                    else:
                        lines = f.readlines()
                        self.playlist = []
                        for line in lines:
                            url = line.strip()
                            if url and ('youtube.com' in url or 'youtu.be' in url):
                                self.playlist.append({'url': url, 'title': url[:50]})
                
                self.update_playlist_display()
                self.log(f"Playlist importada: {len(self.playlist)} músicas")
                self.save_playlist()
            except Exception as e:
                messagebox.showerror("Erro", f"Erro ao importar: {e}")
    
    def save_playlist(self):
        """Salva playlist"""
        try:
            with open(self.playlist_file, 'w', encoding='utf-8') as f:
                json.dump(self.playlist, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.log(f"Erro ao salvar playlist: {e}")
    
    def load_playlist(self):
        """Carrega playlist"""
        if os.path.exists(self.playlist_file):
            try:
                with open(self.playlist_file, 'r', encoding='utf-8') as f:
                    self.playlist = json.load(f)
                self.update_playlist_display()
                self.log(f"Playlist carregada: {len(self.playlist)} músicas")
            except Exception as e:
                self.log(f"Erro ao carregar playlist: {e}")
    
    # ===== FUNÇÕES DO PLAYER =====
    
    def play_audio(self, url):
        """Toca áudio com mpv.net"""
        if not self.mpv_path:
            messagebox.showerror("Erro", "MPV não encontrado!")
            return
        
        self.stop()
        
        try:
            # Comando otimizado para reprodução automática
            cmd = [
                self.mpv_path,
                '--no-video',
                f'--volume={self.volume}',
                '--cache=yes',
                '--cache-secs=30',
                '--demuxer-max-bytes=10M',
                '--demuxer-max-back-bytes=10M',
                '--keep-open=no',  # Fecha quando terminar
                '--no-terminal',
                url
            ]
            
            if self.ytdlp_path:
                ytdl_dir = os.path.dirname(self.ytdlp_path)
                cmd.insert(1, f'--script-opts=ytdl-path={ytdl_dir}')
            
            self.log(f"Tocando: {self.current_title}")
            
            # Iniciar processo
            self.process = subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                stdin=subprocess.PIPE,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            
            self.is_playing = True
            self.is_paused = False
            
            # Atualizar interface
            self.play_btn.config(state=tk.DISABLED)
            self.pause_btn.config(state=tk.NORMAL)
            self.stop_btn.config(state=tk.NORMAL)
            self.status_label.config(text="Tocando", fg="#00ff00")
            
            # Iniciar monitoramento
            self.start_monitoring()
            
        except Exception as e:
            self.log(f"Erro: {e}")
            messagebox.showerror("Erro", f"Erro ao tocar: {e}")
    
    def start_monitoring(self):
        """Inicia thread que monitora o processo"""
        self.stop_position_thread = False
        self.position_thread = threading.Thread(target=self.monitor_process)
        self.position_thread.daemon = True
        self.position_thread.start()
    
    def monitor_process(self):
        """Monitora o processo e avança quando termina"""
        while not self.stop_position_thread and self.process:
            # Verificar se o processo ainda está rodando
            if self.process.poll() is not None:
                # Processo terminou
                self.root.after(0, self.on_process_ended)
                break
            time.sleep(0.5)
    
    def on_process_ended(self):
        """Chamado quando o processo termina"""
        self.is_playing = False
        self.is_paused = False
        
        # Avançar para próxima música automaticamente
        if self.auto_next and self.playlist:
            self.next()
        else:
            # Atualizar interface
            self.play_btn.config(state=tk.NORMAL)
            self.pause_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.DISABLED)
            self.status_label.config(text="Parado", fg="#ffaa00")
            self.progress_bar['value'] = 0
            self.time_current.config(text="0:00")
    
    def play_pause(self):
        """Play/Pause"""
        if not self.is_playing and self.current_index >= 0:
            self.play_current()
        elif self.is_playing and self.is_paused:
            self.resume()
        elif self.is_playing:
            self.pause()
        elif self.playlist and self.current_index == -1:
            self.current_index = 0
            self.play_current()
    
    def pause(self):
        """Pausa"""
        if self.process and self.is_playing and not self.is_paused:
            try:
                self.process.stdin.write(b'cycle pause\n')
                self.process.stdin.flush()
                self.is_paused = True
                self.pause_btn.config(text="Continuar", command=self.resume)
                self.status_label.config(text="Pausado", fg="#ffaa00")
                self.log("Pausado")
            except:
                pass
    
    def resume(self):
        """Continua"""
        if self.process and self.is_paused:
            try:
                self.process.stdin.write(b'cycle pause\n')
                self.process.stdin.flush()
                self.is_paused = False
                self.pause_btn.config(text="Pause", command=self.pause)
                self.status_label.config(text="Tocando", fg="#00ff00")
                self.log("Continuando")
            except:
                pass
    
    def stop(self):
        """Para"""
        self.stop_position_thread = True
        
        if self.process:
            try:
                self.process.terminate()
                self.process = None
            except:
                pass
        
        self.is_playing = False
        self.is_paused = False
        
        self.play_btn.config(state=tk.NORMAL)
        self.pause_btn.config(state=tk.DISABLED, text="Pause", command=self.pause)
        self.stop_btn.config(state=tk.DISABLED)
        self.status_label.config(text="Parado", fg="#ffaa00")
        
        self.progress_bar['value'] = 0
        self.time_current.config(text="0:00")
    
    def next(self):
        """Próxima música"""
        if not self.playlist:
            return
        
        old_index = self.current_index
        
        if self.shuffle_mode:
            if len(self.playlist) > 1:
                new_index = random.randint(0, len(self.playlist)-1)
                while new_index == self.current_index:
                    new_index = random.randint(0, len(self.playlist)-1)
                self.current_index = new_index
            else:
                self.current_index = 0
        else:
            if self.current_index < len(self.playlist)-1:
                self.current_index += 1
            elif self.loop_mode == "all":
                self.current_index = 0
            elif self.loop_mode == "one":
                # Repetir a mesma
                self.play_current()
                return
            else:
                self.stop()
                return
        
        self.play_current()
    
    def previous(self):
        """Música anterior"""
        if not self.playlist:
            return
        
        if self.current_index > 0:
            self.current_index -= 1
        elif self.loop_mode == "all":
            self.current_index = len(self.playlist)-1
        elif self.loop_mode == "one":
            self.play_current()
            return
        else:
            return
        
        self.play_current()
    
    def toggle_loop(self):
        """Alterna modos de loop"""
        modes = ["none", "one", "all"]
        current_idx = modes.index(self.loop_mode)
        next_idx = (current_idx + 1) % len(modes)
        self.loop_mode = modes[next_idx]
        
        texts = {
            "none": "Loop: Nenhum",
            "one": "Loop: Uma",
            "all": "Loop: Todas"
        }
        self.loop_btn.config(text=texts[self.loop_mode])
        self.log(f"Modo loop: {texts[self.loop_mode]}")
    
    def toggle_shuffle(self):
        """Alterna modo aleatório"""
        self.shuffle_mode = not self.shuffle_mode
        text = "Aleatório: On" if self.shuffle_mode else "Aleatório: Off"
        self.shuffle_btn.config(text=text)
        self.log(text)
    
    def change_volume(self, value):
        """Muda volume"""
        if isinstance(value, str):
            value = float(value)
        
        self.volume = int(value)
        self.volume_var.set(self.volume)
        self.volume_label.config(text=f"{self.volume}%")
        
        if self.process and self.is_playing:
            try:
                cmd = f'set volume {self.volume}\n'
                self.process.stdin.write(cmd.encode())
                self.process.stdin.flush()
            except:
                pass
    
    def seek_relative(self, seconds):
        """Avança/retrocede"""
        if self.process and self.is_playing:
            try:
                cmd = f'seek {seconds}\n'
                self.process.stdin.write(cmd.encode())
                self.process.stdin.flush()
            except:
                pass
    
    def add_url_to_playlist(self):
        """Adiciona URL à playlist"""
        url = self.url_entry.get().strip()
        if url:
            self.add_to_playlist(url)
            self.url_entry.delete(0, tk.END)
    
    def play_url_now(self):
        """Toca URL imediatamente"""
        url = self.url_entry.get().strip()
        if url and ('youtube.com' in url or 'youtu.be' in url):
            if not any(item['url'] == url for item in self.playlist):
                self.add_to_playlist(url)
            
            for i, item in enumerate(self.playlist):
                if item['url'] == url:
                    self.current_index = i
                    self.play_current()
                    break
            
            self.url_entry.delete(0, tk.END)
    
    def paste_url(self):
        """Cola URL"""
        try:
            url = pyperclip.paste()
            if url:
                self.url_entry.delete(0, tk.END)
                self.url_entry.insert(0, url)
                self.log("URL colada")
        except Exception as e:
            messagebox.showerror("Erro", f"Erro ao colar: {e}")
    
    def run_updater(self):
        """Executa updater.bat"""
        updater_path = os.path.join(self.base_path, "updater.bat")
        if os.path.exists(updater_path):
            os.startfile(updater_path)
            messagebox.showinfo("Updater", "Updater iniciado!")
    
    def on_closing(self):
        """Quando a janela é fechada"""
        self.stop()
        self.root.destroy()
        sys.exit(0)
    
    def log_system_info(self):
        """Mostra informações no log"""
        self.log("=" * 50)
        self.log("YouTube Audio Player - Iniciado")
        self.log(f"Pasta: {self.base_path}")
        self.log(f"MPV: {'Encontrado' if self.mpv_path else 'Não encontrado'}")
        self.log(f"yt-dlp: {'Encontrado' if self.ytdlp_path else 'Não encontrado'}")
        self.log("=" * 50)
    
    def log(self, message):
        """Adiciona mensagem ao log"""
        if hasattr(self, 'log_text') and self.log_text:
            self.log_text.config(state=tk.NORMAL)
            timestamp = time.strftime("%H:%M:%S")
            self.log_text.insert(tk.END, f"[{timestamp}] {message}\n")
            self.log_text.see(tk.END)
            self.log_text.config(state=tk.DISABLED)
        else:
            print(message)

def main():
    root = tk.Tk()
    app = YouTubeAudioPlayer(root)
    
    # Centralizar
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    root.mainloop()

if __name__ == "__main__":
    main()