# gui.py
# Bu dosya, kullanıcı arayüzünü (GUI) ve kullanıcı ile olan etkileşimleri yönetir.
import customtkinter
import threading
import queue
import time
import json
import tkinter as tk
from datetime import datetime
import re
from agent import VisionAndMemoryAgent
import psutil
try:
    import wmi
    WMI_AVAILABLE = True
except ImportError:
    WMI_AVAILABLE = False
    wmi = None


# ==============================================================================
# MainApp Sınıfı: Arayüz yönetimi ve agent ile iletişimi sağlar.
# ==============================================================================
class MainApp(customtkinter.CTk):
    def __init__(self):
        super().__init__()
        self.message_queue = queue.Queue()
        self.agent = VisionAndMemoryAgent()

        self.title("AI Agent")
        self.geometry("1400x700")

        self.search_popup = None
        self.token_warning_popup = None
        self.search_popup_text = None
        self.code_output_popup = None
        self.code_output_text = None
        # YENİ: Görev Takip Pop-up'ı ve bileşenleri
        self.task_monitor_popup = None
        self.task_plan_label = None
        self.task_table_frame = None


        self.grid_rowconfigure(0, weight=4)
        self.grid_rowconfigure(1, weight=0)
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=4)

        self.project_management_frame = customtkinter.CTkFrame(self, width=250, corner_radius=0)
        self.project_management_frame.grid(row=0, column=0, rowspan=2, sticky="nsew")
        self.project_management_frame.grid_rowconfigure(7, weight=1)

        self.project_label = customtkinter.CTkLabel(self.project_management_frame, text="Proje Yönetimi", font=customtkinter.CTkFont(size=18, weight="bold"))
        self.project_label.grid(row=0, column=0, padx=10, pady=(20, 10), sticky="ew")

        self.project_name_label = customtkinter.CTkLabel(self.project_management_frame, text="Aktif Proje: Yok", font=customtkinter.CTkFont(size=14))
        self.project_name_label.grid(row=1, column=0, padx=10, pady=5, sticky="ew")

        self.project_listbox_label = customtkinter.CTkLabel(self.project_management_frame, text="Mevcut Projeler", font=customtkinter.CTkFont(size=14, weight="bold"))
        self.project_listbox_label.grid(row=2, column=0, padx=10, pady=(10, 0), sticky="ew")

        self.project_listbox = tk.Listbox(self.project_management_frame, 
                                        bg="#343638", fg="#dce4ee", 
                                        selectbackground="#1f6aa5", selectforeground="white", 
                                        borderwidth=0, highlightthickness=0, font=("Helvetica", 12))
        self.project_listbox.grid(row=3, column=0, padx=10, pady=5, sticky="nsew")
        self.project_listbox.bind("<<ListboxSelect>>", self.on_project_select)

        self.project_name_entry = customtkinter.CTkEntry(self.project_management_frame, placeholder_text="Yeni proje adı")
        self.project_name_entry.grid(row=4, column=0, padx=10, pady=5, sticky="ew")

        self.create_project_button = customtkinter.CTkButton(self.project_management_frame, text="Proje Oluştur / Değiştir", command=self.create_or_change_project)
        self.create_project_button.grid(row=5, column=0, padx=10, pady=5, sticky="ew")

        self.delete_project_button = customtkinter.CTkButton(self.project_management_frame, text="Seçili Projeyi Sil", command=self.delete_selected_project, fg_color="red")
        self.delete_project_button.grid(row=6, column=0, padx=10, pady=5, sticky="ew")

        self.top_right_panel = customtkinter.CTkFrame(self)
        self.top_right_panel.grid(row=0, column=1, padx=10, pady=(10, 5), sticky="nsew")
        self.top_right_panel.grid_columnconfigure(0, weight=3)
        self.top_right_panel.grid_columnconfigure(1, weight=2)
        self.top_right_panel.grid_rowconfigure(0, weight=1)

        self.chat_panel = customtkinter.CTkTextbox(self.top_right_panel, wrap="word", state="disabled")
        self.chat_panel.grid(row=0, column=0, padx=(0, 5), pady=0, sticky="nsew")
        self.chat_panel.tag_config("user", foreground="#8aff8a")
        self.chat_panel.tag_config("ai", foreground="#8ab2ff")
        self.chat_panel.tag_config("system", foreground="#d9d9d9")
        self.chat_panel.tag_config("error", foreground="#ff6347")

        self.llm_log_panel = customtkinter.CTkTextbox(self.top_right_panel, wrap="word", state="disabled")
        self.llm_log_panel.grid(row=0, column=1, padx=(5, 0), pady=0, sticky="nsew")
        
        self.bottom_right_panel = customtkinter.CTkFrame(self)
        self.bottom_right_panel.grid(row=1, column=1, padx=10, pady=(5, 10), sticky="nsew")
        self.bottom_right_panel.grid_columnconfigure(0, weight=1)
        self.bottom_right_panel.grid_columnconfigure(1, weight=2)

        self.system_monitor_frame = customtkinter.CTkFrame(self.bottom_right_panel)
        self.system_monitor_frame.grid(row=0, column=0, padx=5, pady=5, sticky="nsew")
        self.system_monitor_frame.grid_columnconfigure(0, weight=1)
        self.system_monitor_frame.grid_columnconfigure(1, weight=1)

        self.monitor_label = customtkinter.CTkLabel(self.system_monitor_frame, text="Sistem Monitörü", font=customtkinter.CTkFont(size=14, weight="bold"))
        self.monitor_label.grid(row=0, column=0, columnspan=2, padx=5, pady=(5, 0), sticky="ew")

        self.cpu_usage_label = customtkinter.CTkLabel(self.system_monitor_frame, text="CPU: %--", font=("Helvetica", 12))
        self.cpu_usage_label.grid(row=1, column=0, padx=5, pady=(5, 0), sticky="w")
        self.cpu_temp_label = customtkinter.CTkLabel(self.system_monitor_frame, text="Sıcaklık: -°C", font=("Helvetica", 12))
        self.cpu_temp_label.grid(row=1, column=1, padx=5, pady=(5, 0), sticky="e")

        self.gpu_usage_label = customtkinter.CTkLabel(self.system_monitor_frame, text="GPU: %--", font=("Helvetica", 12))
        self.gpu_usage_label.grid(row=2, column=0, padx=5, pady=0, sticky="w")
        self.gpu_temp_label = customtkinter.CTkLabel(self.system_monitor_frame, text="Sıcaklık: -°C", font=("Helvetica", 12))
        self.gpu_temp_label.grid(row=2, column=1, padx=5, pady=0, sticky="e")

        self.ram_usage_label = customtkinter.CTkLabel(self.system_monitor_frame, text="RAM: %--", font=("Helvetica", 12))
        self.ram_usage_label.grid(row=3, column=0, padx=5, pady=0, sticky="w")
        self.power_label = customtkinter.CTkLabel(self.system_monitor_frame, text="Güç: - W", font=("Helvetica", 12))
        self.power_label.grid(row=3, column=1, padx=5, pady=0, sticky="e")
        
        self.input_frame = customtkinter.CTkFrame(self.bottom_right_panel)
        self.input_frame.grid(row=0, column=1, padx=5, pady=5, sticky="nsew")
        self.input_frame.grid_rowconfigure(0, weight=1)
        self.input_frame.grid_columnconfigure(0, weight=1)

        self.user_input = customtkinter.CTkEntry(self.input_frame, placeholder_text="Komutunuzu veya mesajınızı girin...")
        self.user_input.grid(row=0, column=0, padx=(0, 10), pady=10, sticky="ew")
        self.user_input.bind("<Return>", self.send_message)

        # YENİ: Durdur butonu
        self.send_button = customtkinter.CTkButton(self.input_frame, text="Gönder", command=self.send_message)
        self.send_button.grid(row=0, column=1, padx=(0, 5), pady=10)
        self.stop_button = customtkinter.CTkButton(self.input_frame, text="Durdur", command=self.stop_agent, fg_color="orange")
        self.stop_button.grid(row=0, column=2, padx=(5, 0), pady=10)

        self.load_projects()
        if not self.agent.list_projects():
            self.show_project_creation_popup()
        else:
            self.agent.set_project(self.project_listbox.get(0))
            self.project_name_label.configure(text=f"Aktif Proje: {self.agent.memory_manager.project_name}")
            self.reload_chat_history()
            self.show_welcome_message() # Program açıldığında da karşılama mesajı göster
            
        self.after(50, self.check_message_queue)
        self.after(1000, self.update_system_metrics)

        # YENİ: Görev Takip Butonu
        self.task_monitor_button = customtkinter.CTkButton(self.project_management_frame, text="Görevleri Görüntüle", command=self.create_task_monitor_popup)
        self.task_monitor_button.grid(row=8, column=0, padx=10, pady=5, sticky="ew")

            
    def _get_appearance_mode_color(self, name):
        if customtkinter.get_appearance_mode() == "Dark":
            return customtkinter.ThemeManager.theme["CTkTextbox"]["fg_color"][0] if name == "text_box_bg" else customtkinter.ThemeManager.theme["CTkLabel"]["text_color"][0]
        else:
            return customtkinter.ThemeManager.theme["CTkTextbox"]["fg_color"][1] if name == "text_box_bg" else customtkinter.ThemeManager.theme["CTkLabel"]["text_color"][1]

    def load_projects(self):
        self.project_listbox.delete(0, tk.END)
        projects = self.agent.list_projects()
        for project in projects:
            self.project_listbox.insert(tk.END, project)

    def on_project_select(self, event):
        selection = self.project_listbox.curselection()
        if selection:
            selected_project = self.project_listbox.get(selection[0])
            self.agent.set_project(selected_project)
            self.project_name_label.configure(text=f"Aktif Proje: {self.agent.memory_manager.project_name}")
            self.reload_chat_history()
            self.show_welcome_message() # Proje seçildiğinde karşılama mesajı göster

    def create_or_change_project(self):
        project_name = self.project_name_entry.get().strip()
        if project_name:
            self.agent.set_project(project_name)
            self.project_name_label.configure(text=f"Aktif Proje: {self.agent.memory_manager.project_name}")
            self.load_projects()
            self.project_name_entry.delete(0, customtkinter.END)
            self.reload_chat_history()
            self.show_welcome_message() # Yeni proje oluşturulduğunda karşılama mesajı göster
        else:
            self.add_message_to_chat("Sistem", "Lütfen bir proje adı girin.")

    # ==================================================================
    # YENİ EKLENEN FONKSİYON
    # ==================================================================
    def show_welcome_message(self):
        """
        Ajanın göreve hazır olduğunu belirten bir karşılama mesajı gösterir.
        """
        # Arayüzün yüklenmesi için kısa bir gecikme ekleniyor.
        self.after(500, lambda: self.add_message_to_chat("AI", "Merhaba, size nasıl yardımcı olabilirim? Görevlerinizi bekliyorum."))
    # ==================================================================

    def delete_selected_project(self, event=None):
        selection = self.project_listbox.curselection()
        if selection:
            selected_project = self.project_listbox.get(selection[0])
            response = self.agent.delete_project(selected_project)
            self.add_message_to_chat("Sistem", response)
            
            self.load_projects()
            remaining_projects = self.agent.list_projects()
            if remaining_projects:
                self.agent.set_project(remaining_projects[0])
            else:
                self.agent.memory_manager.project_name = None
                self.agent.memory_manager.memory = []
                self.agent.memory_manager.project_state_file = None
                self.show_project_creation_popup()
                
            self.project_name_label.configure(text=f"Aktif Proje: {self.agent.memory_manager.project_name or 'Yok'}")
            self.reload_chat_history()
        else:
            self.add_message_to_chat("Sistem", "Lütfen silmek için bir proje seçin.")

    def show_project_creation_popup(self):
        popup = customtkinter.CTkToplevel(self)
        popup.title("Yeni Proje Oluştur")
        popup.geometry("300x150")
        
        self.update_idletasks()
        main_width = self.winfo_width()
        main_height = self.winfo_height()
        popup_width = 300
        popup_height = 150
        x = self.winfo_x() + (main_width - popup_width) // 2
        y = self.winfo_y() + (main_height - popup_height) // 2
        popup.geometry(f"{popup_width}x{popup_height}+{x}+{y}")
        
        popup.grab_set()

        popup_label = customtkinter.CTkLabel(popup, text="Lütfen yeni bir proje adı girin:", font=customtkinter.CTkFont(size=14))
        popup_label.pack(padx=20, pady=10)

        project_entry = customtkinter.CTkEntry(popup, placeholder_text="Proje adı")
        project_entry.pack(padx=20, pady=5)
        
        def create_project():
            project_name = project_entry.get().strip()
            if project_name:
                self.agent.set_project(project_name)
                self.project_name_label.configure(text=f"Aktif Proje: {project_name}")
                self.add_message_to_chat("Sistem", f"'{project_name}' projesi oluşturuldu.")
                self.load_projects()
                self.reload_chat_history()
                self.show_welcome_message() # Popup'tan proje oluşturulunca da mesaj göster
                popup.destroy()
            else:
                popup_label.configure(text="Proje adı boş olamaz. Lütfen girin!")

        create_button = customtkinter.CTkButton(popup, text="Proje Oluştur", command=create_project)
        create_button.pack(padx=20, pady=10)
        project_entry.bind("<Return>", lambda event: create_project())
    
    def reload_chat_history(self):
        self.chat_panel.configure(state="normal")
        self.chat_panel.delete("1.0", "end")
        self.llm_log_panel.configure(state="normal")
        self.llm_log_panel.delete("1.0", "end")
        
        if self.agent.memory_manager.project_name:
            self.add_message_to_chat("Sistem", f"'{self.agent.memory_manager.project_name}' projesinin sohbet geçmişi yüklendi.")
        
        for message in self.agent.memory_manager.memory:
            role = message['role'].capitalize()
            content = message['content']
            if role == "User":
                self.add_message_to_chat("Kullanıcı", content)
            elif role == "Assistant":
                match = re.search(r'```json\s*(.*?)\s*```', content, re.DOTALL)
                if match:
                    json_content = match.group(1)
                    try:
                        parsed = json.loads(self.agent.memory_manager._clean_json_string(json_content))
                        thought = parsed.get("thought", "")
                        self.add_message_to_chat("AI", thought)
                        self.add_message_to_llm_panel(json.dumps(parsed.get("actions", []), indent=2))
                    except json.JSONDecodeError:
                        self.add_message_to_chat("AI", content)
                else:
                    self.add_message_to_chat("AI", content)

        self.chat_panel.configure(state="disabled")
        self.llm_log_panel.configure(state="disabled")

    def add_message_to_chat(self, sender, message):
        self.chat_panel.configure(state="normal")
        tag = ""
        if sender == "Kullanıcı":
            tag = "user"
        elif sender == "AI":
            tag = "ai"
        elif sender == "Sistem":
            tag = "system"
        else:
            tag = "error"

        # Konsola da yazdır
        print(f"[{sender}]: {message}")

        self.chat_panel.insert("end", f"[{sender}]: ", (tag,))
        self.chat_panel.insert("end", f"{message}\n\n")
        self.chat_panel.configure(state="disabled")
        self.chat_panel.see("end")

    def add_message_to_llm_panel(self, message):
        self.llm_log_panel.configure(state="normal")

        # Konsola da yazdır
        print(f"⚙️ Sistem: {message}")

        self.llm_log_panel.insert("end", message)
        self.llm_log_panel.configure(state="disabled")
        self.llm_log_panel.see("end")

    def send_message(self, event=None):
        user_message = self.user_input.get()
        if user_message.strip():
            self.add_message_to_chat("Kullanıcı", user_message)
            self.user_input.delete(0, customtkinter.END)
            self.send_button.configure(state="disabled", text="Düşünüyor...")
            
            # YENİ: Ajanın çalışmasını durdurma özelliği
            self.agent.stop_signal = False
            thread = threading.Thread(target=self.agent.run_task_autonomously, args=(user_message, self.message_queue))
            thread.start()
            
    def stop_agent(self):
        self.agent.stop_signal = True
        self.add_message_to_chat("Sistem", "Ajanın görevi durdurma sinyali gönderildi.")

    def create_search_popup(self):
        if self.search_popup is None or not self.search_popup.winfo_exists():
            self.search_popup = customtkinter.CTkToplevel(self)
            self.search_popup.title("Arka Plan Görevi")
            self.search_popup.geometry("400x150")
            
            main_x = self.winfo_x()
            main_y = self.winfo_y()
            main_width = self.winfo_width()
            self.search_popup.geometry(f"+{main_x + main_width - 410}+{main_y + 50}")

            self.search_popup.resizable(False, False)
            self.search_popup.protocol("WM_DELETE_WINDOW", self.close_search_popup)
            
            popup_label = customtkinter.CTkLabel(self.search_popup, text="Araştırma İlerlemesi", font=customtkinter.CTkFont(size=14, weight="bold"))
            popup_label.pack(padx=10, pady=(10, 5))

            self.search_popup_text = customtkinter.CTkTextbox(self.search_popup, wrap="word", height=100)
            self.search_popup_text.pack(padx=10, pady=5, fill="both", expand=True)
            self.search_popup_text.configure(state="disabled")
        self.search_popup.lift()
    
    def create_code_output_popup(self):
        if self.code_output_popup is None or not self.code_output_popup.winfo_exists():
            self.code_output_popup = customtkinter.CTkToplevel(self)
            self.code_output_popup.title("Kod Çıktısı")
            self.code_output_popup.geometry("600x400")

            self.update_idletasks()
            main_x = self.winfo_x()
            main_y = self.winfo_y()
            main_width = self.winfo_width()
            self.code_output_popup.geometry(f"+{main_x + (main_width - 600) // 2}+{main_y + 50}")
            self.code_output_popup.resizable(False, False)
            self.code_output_popup.protocol("WM_DELETE_WINDOW", self.close_code_output_popup)

            popup_label = customtkinter.CTkLabel(self.code_output_popup, text="Python Kod Çıktısı", font=customtkinter.CTkFont(size=14, weight="bold"))
            popup_label.pack(padx=10, pady=(10, 5))

            self.code_output_text = customtkinter.CTkTextbox(self.code_output_popup, wrap="word", height=300, font=("Courier", 12))
            self.code_output_text.pack(padx=10, pady=5, fill="both", expand=True)
            self.code_output_text.configure(state="disabled")
            
            close_button = customtkinter.CTkButton(self.code_output_popup, text="Kapat", command=self.close_code_output_popup)
            close_button.pack(padx=10, pady=(0, 10))
        self.code_output_popup.lift()

    def update_code_output_popup(self, message):
        if self.code_output_popup is None or not self.code_output_popup.winfo_exists():
            self.create_code_output_popup()
        
        # Konsola da yazdır
        print(f"⚙️ Kod Çıktısı: {message}")
        
        self.code_output_text.configure(state="normal")
        self.code_output_text.insert("end", f"{message}\n")
        self.code_output_text.configure(state="disabled")
        self.code_output_text.see("end")

    def close_code_output_popup(self):
        if self.code_output_popup and self.code_output_popup.winfo_exists():
            self.code_output_popup.destroy()
            self.code_output_popup = None
    
    def create_token_warning_popup(self):
        if self.token_warning_popup is None or not self.token_warning_popup.winfo_exists():
            self.token_warning_popup = customtkinter.CTkToplevel(self)
            self.token_warning_popup.title("Hafıza Uyarısı")
            self.token_warning_popup.geometry("400x200")
            
            main_x = self.winfo_x()
            main_y = self.winfo_y()
            main_width = self.winfo_width()
            self.token_warning_popup.geometry(f"+{main_x + main_width - 410}+{main_y + 50}")

            self.token_warning_popup.resizable(False, False)
            
            popup_label = customtkinter.CTkLabel(self.token_warning_popup, text="Hafıza Uyarısı", font=customtkinter.CTkFont(size=14, weight="bold"))
            popup_label.pack(padx=10, pady=(10, 5))

            self.token_warning_text = customtkinter.CTkTextbox(self.token_warning_popup, wrap="word", height=100)
            self.token_warning_text.pack(padx=10, pady=5, fill="both", expand=True)
            self.token_warning_text.configure(state="disabled")

            close_button = customtkinter.CTkButton(self.token_warning_popup, text="Kapat", command=self.close_token_warning_popup)
            close_button.pack(padx=10, pady=(0, 10))

        self.token_warning_popup.lift()
        
    def update_token_warning_popup(self, message):
        if self.token_warning_popup is None or not self.token_warning_popup.winfo_exists():
            self.create_token_warning_popup()
            
        # Konsola da yazdır
        print(f"⚠️ UYARI: {message}")

        self.token_warning_text.configure(state="normal")
        self.token_warning_text.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.token_warning_text.configure(state="disabled")
        self.token_warning_text.see("end")

    def close_token_warning_popup(self):
        if self.token_warning_popup and self.token_warning_popup.winfo_exists():
            self.token_warning_popup.destroy()
            self.token_warning_popup = None

    def update_search_popup(self, message):
        if self.search_popup is None or not self.search_popup.winfo_exists():
            self.create_search_popup()
            
        # Konsola da yazdır
        print(f"🔍 Araştırma İlerlemesi: {message}")

        self.search_popup_text.configure(state="normal")
        self.search_popup_text.insert("end", f"[{datetime.now().strftime('%H:%M:%S')}] {message}\n")
        self.search_popup_text.configure(state="disabled")
        self.search_popup_text.see("end")
            
    def close_search_popup(self):
        if self.search_popup and self.search_popup.winfo_exists():
            self.search_popup.destroy()
            self.search_popup = None
            
    # YENİ: Görev Takip Pop-up'ı oluşturan fonksiyon
    def create_task_monitor_popup(self):
        if self.task_monitor_popup is None or not self.task_monitor_popup.winfo_exists():
            self.task_monitor_popup = customtkinter.CTkToplevel(self)
            self.task_monitor_popup.title("Görev Takibi")
            self.task_monitor_popup.geometry("800x600")

            self.update_idletasks()
            main_x = self.winfo_x()
            main_y = self.winfo_y()
            main_width = self.winfo_width()
            self.task_monitor_popup.geometry(f"+{main_x + (main_width - 800) // 2}+{main_y + 50}")
            self.task_monitor_popup.protocol("WM_DELETE_WINDOW", self.close_task_monitor_popup)

            popup_frame = customtkinter.CTkFrame(self.task_monitor_popup)
            popup_frame.pack(fill="both", expand=True, padx=10, pady=10)
            
            self.task_plan_label = customtkinter.CTkLabel(popup_frame, text="Aktif Görev Planı: Henüz görev yok.", font=customtkinter.CTkFont(size=14, weight="bold"))
            self.task_plan_label.pack(padx=10, pady=10, anchor="w")

            self.task_table_frame = customtkinter.CTkScrollableFrame(popup_frame)
            self.task_table_frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

            # Başlık satırı
            header_frame = customtkinter.CTkFrame(self.task_table_frame, fg_color="transparent")
            header_frame.grid_columnconfigure(0, weight=1)
            header_frame.grid_columnconfigure(1, weight=3)
            header_frame.grid_columnconfigure(2, weight=1)
            header_frame.pack(fill="x")
            customtkinter.CTkLabel(header_frame, text="Adım", font=("Helvetica", 12, "bold")).grid(row=0, column=0, padx=5, pady=5, sticky="ew")
            customtkinter.CTkLabel(header_frame, text="Açıklama", font=("Helvetica", 12, "bold")).grid(row=0, column=1, padx=5, pady=5, sticky="ew")
            customtkinter.CTkLabel(header_frame, text="Durum", font=("Helvetica", 12, "bold")).grid(row=0, column=2, padx=5, pady=5, sticky="ew")
        
        # Eğer bir görev varsa, tabloyu anında güncelle
        if self.agent.current_task_state["task_plan"]:
            self.update_task_table(self.agent.current_task_state["task_plan"], self.agent.current_task_state["current_step_number"], self.agent.current_task_state["state"])

        self.task_monitor_popup.lift()
        self.task_monitor_popup.grab_set()

    def close_task_monitor_popup(self):
        if self.task_monitor_popup and self.task_monitor_popup.winfo_exists():
            self.task_monitor_popup.destroy()
            self.task_monitor_popup = None

    # YENİ: Görev tablosunu güncelleyen fonksiyon
    def update_task_table(self, task_plan, current_step, status):
        if self.task_monitor_popup is None or not self.task_monitor_popup.winfo_exists():
            self.create_task_monitor_popup()

        if self.task_plan_label:
            # Planın ilk satırını başlık olarak ayarla
            task_title = task_plan.splitlines()[0]
            self.task_plan_label.configure(text=f"Aktif Görev Planı: {task_title}")

        # Tabloyu temizle ve yeniden oluştur
        for widget in self.task_table_frame.winfo_children():
            widget.destroy()

        # Her adım için bir satır oluştur
        for i, step in enumerate(task_plan.splitlines()):
            step_number = i + 1
            step_status = "Bekliyor"
            if step_number < current_step:
                step_status = "Tamamlandı"
            elif step_number == current_step:
                step_status = status
            
            row_frame = customtkinter.CTkFrame(self.task_table_frame, fg_color="transparent")
            row_frame.grid_columnconfigure(0, weight=1)
            row_frame.grid_columnconfigure(1, weight=3)
            row_frame.grid_columnconfigure(2, weight=1)
            row_frame.pack(fill="x")

            step_label = customtkinter.CTkLabel(row_frame, text=f"Adım {step_number}", font=("Helvetica", 12))
            step_label.grid(row=0, column=0, padx=5, pady=2, sticky="ew")

            desc_label = customtkinter.CTkLabel(row_frame, text=step.strip(), font=("Helvetica", 12), anchor="w")
            desc_label.grid(row=0, column=1, padx=5, pady=2, sticky="ew")
            
            status_color = "green" if "Tamamlandı" in step_status else ("orange" if "Devam ediyor" in step_status else "gray")
            status_label = customtkinter.CTkLabel(row_frame, text=step_status, font=("Helvetica", 12, "bold"), text_color=status_color)
            status_label.grid(row=0, column=2, padx=5, pady=2, sticky="ew")

    def check_message_queue(self):
        try:
            while not self.message_queue.empty():
                message_type, content = self.message_queue.get_nowait()
                
                if message_type == "search_progress":
                    self.update_search_popup(content)
                elif message_type == "search_finished":
                    self.update_search_popup(content)
                    self.after(5000, self.close_search_popup)
                elif message_type == "background_search_result":
                    self.add_message_to_chat("Sistem", "Arka plan araştırması tamamlandı. Sonuçlar işleniyor...")
                    thread = threading.Thread(target=self.agent.run_task_autonomously, args=(content, self.message_queue))
                    thread.start()
                elif message_type == "chat_response":
                    self.add_message_to_chat("AI", content)
                    self.send_button.configure(state="normal", text="Gönder")
                elif message_type == "task_step_completed":
                    self.send_button.configure(state="normal", text="Gönder")
                elif message_type == "llm_thought_log":
                    self.add_message_to_llm_panel(content + "\n")
                elif message_type == "llm_raw_stream":
                    self.add_message_to_llm_panel(content)
                elif message_type == "llm_thought_output_end":
                    self.add_message_to_llm_panel("\n\n")
                elif message_type == "actions":
                    self.add_message_to_llm_panel("⚙️ Sistem: Eylem planı işleniyor...\n\n")
                elif message_type == "final_report":
                    self.add_message_to_chat("AI", "\nAgent eylemleri tamamladı. İşte rapor:\n" + content)
                    self.send_button.configure(state="normal", text="Gönder")
                elif message_type == "error":
                    self.add_message_to_chat("Sistem", f"Hata: {content}")
                    self.send_button.configure(state="normal", text="Gönder")
                elif message_type == "agent_log":
                    self.add_message_to_llm_panel(f"⚙️ Sistem: {content}\n")
                elif message_type == "token_warning" or message_type == "token_critical":
                    self.update_token_warning_popup(content)
                elif message_type == "code_output":
                    self.update_code_output_popup(content)
                elif message_type == "task_update":
                    # YENİ: Görev takibini güncelleme
                    task_plan, current_step, status = content
                    self.update_task_table(task_plan, current_step, status)
                elif message_type == "stop_signal_received":
                    self.add_message_to_chat("Sistem", "Görev durduruldu.")
                    self.send_button.configure(state="normal", text="Gönder")

        except queue.Empty:
            pass
        finally:
            self.after(50, self.check_message_queue)

    def get_cpu_temp(self):
        try:
            temps = psutil.sensors_temperatures()
            if 'coretemp' in temps:
                return temps['coretemp'][0].current
            elif 'acpitz' in temps:
                return temps['acpitz'][0].current
            elif 'cpu_thermal' in temps:
                return temps['cpu_thermal'][0].current
        except Exception:
            return None
        return None

    def get_gpu_info(self):
        if not WMI_AVAILABLE:
            return None, None, None
        try:
            c = wmi.WMI(namespace="root\OpenHardwareMonitor")
            gpu_temp, gpu_power, gpu_usage = None, None, None
            for sensor in c.Sensor():
                if sensor.SensorType == 'Temperature' and 'GPU' in sensor.Name:
                    gpu_temp = sensor.Value
                if sensor.SensorType == 'Power' and 'GPU' in sensor.Name:
                    gpu_power = sensor.Value
                if sensor.SensorType == 'Load' and 'GPU Core' in sensor.Name:
                    gpu_usage = sensor.Value
            return gpu_usage, gpu_temp, gpu_power
        except Exception:
            try:
                w = wmi.WMI(namespace=r"root\cimv2")
                gpu_info = w.query("SELECT * FROM Win32_VideoController")
                return "N/A", None, None
            except Exception:
                return None, None, None


    def update_system_metrics(self):
        try:
            cpu_usage = psutil.cpu_percent(interval=None)
            ram = psutil.virtual_memory()
            ram_usage = ram.percent
            cpu_temp = self.get_cpu_temp()

            self.cpu_usage_label.configure(text=f"CPU: %{cpu_usage:.1f}")
            if cpu_temp is not None:
                self.cpu_temp_label.configure(text=f"Sıcaklık: {cpu_temp:.1f}°C")

            self.ram_usage_label.configure(text=f"RAM: %{ram_usage:.1f}")

            gpu_usage, gpu_temp, gpu_power = self.get_gpu_info()
            
            if isinstance(gpu_usage, (int, float)):
                self.gpu_usage_label.configure(text=f"GPU: %{gpu_usage:.1f}")
            elif gpu_usage is not None:
                self.gpu_usage_label.configure(text="GPU: N/A")
            else:
                self.gpu_usage_label.configure(text="GPU: %--")
            
            if gpu_temp is not None:
                self.gpu_temp_label.configure(text=f"Sıcaklık: {gpu_temp:.1f}°C")
            else:
                self.gpu_temp_label.configure(text="Sıcaklık: -°C")
                
            if gpu_power is not None:
                self.power_label.configure(text=f"Güç: {gpu_power:.1f} W")
            else:
                self.power_label.configure(text="Güç: - W")
            
        except Exception as e:
            print(f"Sistem metrikleri güncellenirken hata oluştu: {e}")
        
        self.after(1000, self.update_system_metrics)
