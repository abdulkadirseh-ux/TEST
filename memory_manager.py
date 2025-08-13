# memory_manager.py
# Bu dosya, ajanın hafıza yönetimi, proje durumu ve hata bilgisini kaydetme işlevlerini içerir.
import os
import json
import re
from datetime import datetime
import shutil

class MemoryManager:
    def __init__(self, max_context_window):
        self.MAX_CONTEXT_WINDOW = max_context_window
        self.memory = []
        self.action_log = []
        self.base_project_path = os.path.join(os.path.expanduser('~'), 'Desktop', 'AI_Agent_Projects')
        os.makedirs(self.base_project_path, exist_ok=True)
        self.project_name = None
        self.project_path = None
        self.project_state_file = None
        self.GENERAL_KNOWLEDGE_FILE = "general_knowledge.json"
        self.general_knowledge = self.load_general_knowledge()
        self.last_known_error = None
        self.last_failed_action = None
        
    def _clean_json_string(self, json_string):
        """Sondaki virgülleri (trailing commas) JSON metninden temizler."""
        json_string = re.sub(r',\s*}', '}', json_string)
        json_string = re.sub(r',\s*]', ']', json_string)
        return json_string

    def load_general_knowledge(self):
        if os.path.exists(self.GENERAL_KNOWLEDGE_FILE):
            try:
                with open(self.GENERAL_KNOWLEDGE_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except (json.JSONDecodeError, FileNotFoundError) as e:
                print(f"Genel bilgi dosyası yüklenirken hata oluştu: {e}. Yeni bir dosya oluşturulacak.")
        return []

    def save_general_knowledge(self, log_entry, message_queue=None):
        self.general_knowledge.append(log_entry)
        try:
            with open(self.GENERAL_KNOWLEDGE_FILE, 'w', encoding='utf-8') as f:
                json.dump(self.general_knowledge, f, ensure_ascii=False, indent=4)
            if message_queue:
                message_queue.put(("agent_log", "Akıllı Hata Hafızası güncellendi."))
        except Exception as e:
            if message_queue:
                message_queue.put(("agent_log", f"Hata: Genel bilgi dosyası kaydedilirken hata oluştu: {e}"))

    def get_relevant_knowledge(self, user_message, error_message=None):
        relevant_knowledge = []
        search_query = user_message.lower()
        if error_message:
            search_query += " " + error_message.lower()
        
        for entry in self.general_knowledge:
            if isinstance(entry, dict):
                problem_str = json.dumps(entry.get("failed_action", ""))
                if search_query in entry.get("problem_context", "").lower() or search_query in problem_str.lower():
                    relevant_knowledge.append(entry)
        
        return relevant_knowledge[:3]

    def _get_token_count(self, text):
        return len(text.split()) * 2.75

    def _manage_context_window(self, user_message, message_queue=None):
        reminder_string = None
        
        total_string = json.dumps(self.memory, ensure_ascii=False) + user_message
        current_token_count = self._get_token_count(total_string)
        
        if current_token_count > self.MAX_CONTEXT_WINDOW * 0.70 and current_token_count <= self.MAX_CONTEXT_WINDOW * 0.71:
            if message_queue:
                message_queue.put(("token_warning", f"UYARI: Hafıza %70 doluluğa ulaştı. Bir sonraki adımda kritik işlem başlayacak."))
        
        if current_token_count > self.MAX_CONTEXT_WINDOW * 0.85:
            if message_queue:
                message_queue.put(("token_critical", "KRİTİK: Hafıza %85 limitini aştı. Durum raporu oluşturuluyor ve hafıza temizleniyor..."))
            
            summary_content = self._get_project_context(is_reminder=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            if self.project_path:
                project_summary_path = os.path.join(self.project_path, f"proje_ozeti_{timestamp}.txt")
                with open(project_summary_path, "w", encoding="utf-8") as f:
                    f.write(summary_content)
                if message_queue:
                    message_queue.put(("agent_log", f"Proje özeti başarıyla '{project_summary_path}' adresine kaydedildi."))
            
            reminder_string = self._get_project_context(is_reminder=True)
            
            self.memory = []
            self.action_log = []
            
            if message_queue:
                message_queue.put(("agent_log", "Hafıza başarıyla temizlendi. Görev durum raporuyla devam ediyor."))
        
        return reminder_string

    def get_project_state_file(self):
        if not self.project_name:
            return None
        project_path = os.path.join(self.base_project_path, self.project_name)
        os.makedirs(project_path, exist_ok=True)
        return os.path.join(project_path, "project_state.json")

    def set_project(self, project_name):
        if self.project_name != project_name:
            self.project_name = project_name
            self.project_path = os.path.join(self.base_project_path, self.project_name)
            
            is_new_project = not os.path.exists(self.project_path)
            os.makedirs(self.project_path, exist_ok=True)
            
            if is_new_project:
                self._copy_guidance_files_to_project()

            self.project_state_file = self.get_project_state_file()
            self.load_project_state()
            return f"Proje '{self.project_name}' olarak değiştirildi ve hafızası yüklendi."
        return f"Proje zaten '{self.project_name}'."

    def _copy_guidance_files_to_project(self):
        """
        Yeni bir proje oluşturulduğunda, ana dizindeki `kodlar.py` dosyasını
        yeni proje klasörüne kopyalar.
        """
        try:
            source_kodlar_path = os.path.join(os.getcwd(), 'kodlar.py')
            if os.path.exists(source_kodlar_path):
                destination_path = os.path.join(self.project_path, 'kodlar.py')
                shutil.copy(source_kodlar_path, destination_path)
                print(f"Bilgi: 'kodlar.py' dosyası yeni proje klasörüne kopyalandı: {self.project_path}")
            else:
                print(f"Uyarı: Ana dizinde 'kodlar.py' bulunamadı, kopyalanamadı.")
        except Exception as e:
            print(f"Hata: Rehber dosyalar yeni projeye kopyalanırken bir sorun oluştu: {e}")

    def list_projects(self):
        projects = [d for d in os.listdir(self.base_project_path) if os.path.isdir(os.path.join(self.base_project_path, d))]
        return projects

    def delete_project(self, project_name):
        project_path = os.path.join(self.base_project_path, project_name)
        if os.path.exists(project_path) and os.path.isdir(project_path):
            shutil.rmtree(project_path)
            return f"Proje '{project_name}' başarıyla silindi."
        return f"Proje '{project_name}' bulunamadı veya zaten silinmiş."

    def get_desktop_path(self):
        return os.path.join(os.path.expanduser('~'), 'Desktop')

    def save_project_state(self):
        if self.project_state_file:
            state = {"memory": self.memory, "action_log": self.action_log}
            with open(self.project_state_file, "w", encoding="utf-8") as f:
                json.dump(state, f, ensure_ascii=False, indent=4)

    def load_project_state(self):
        self.memory = []
        self.action_log = []
        if self.project_state_file and os.path.exists(self.project_state_file):
            try:
                with open(self.project_state_file, "r", encoding="utf-8") as f:
                    state = json.load(f)
                    self.memory = state.get("memory", [])
                    self.action_log = state.get("action_log", [])
                print(f"Proje '{self.project_name}' için hafıza yüklendi.")
            except (json.JSONDecodeError, FileNotFoundError) as e:
                print(f"Proje durumu yüklenirken hata oluştu: {e}. Yeni bir oturum başlatılıyor.")
        else:
            print(f"Proje '{self.project_name}' için kayıtlı durum bulunamadı, yeni bir oturum başlatılıyor.")

    def _get_safe_project_path(self, path):
        """
        Gelen yolun proje klasörü içinde kalmasını sağlar veya tam yolu doğrudan kabul eder.
        """
        if not path:
            raise Exception("Boş veya geçersiz yol parametresi.")

        if os.path.isabs(path):
            return path
        
        if not self.project_name:
            raise Exception("Aktif bir proje olmadan göreceli yol kullanılamaz.")

        project_dir = os.path.join(self.base_project_path, self.project_name)
        full_path = os.path.join(project_dir, path)
        
        if not os.path.realpath(full_path).startswith(os.path.realpath(project_dir)):
            raise Exception(f"Güvenlik hatası: '{path}' proje dizini dışına çıkmaya çalışıyor.")
            
        return full_path

    def _get_project_context(self, is_reminder=False):
        """
        GÜNCELLEME: Projenin güncel durumu hakkında daha detaylı bir metin oluşturur.
        Bu metin, her adımın sonucunu ve durumunu daha açıkça belirtir.
        """
        from filesystem_commands import FileSystemCommands
        fs = FileSystemCommands(self)
        
        file_structure = "Aktif proje klasörü yok."
        if self.project_path and os.path.exists(self.project_path):
            file_structure = fs.list_files_and_folders()

        context = ""
        
        if is_reminder:
            completed_summary = "Henüz tamamlanan bir işlem yok."
            if self.action_log:
                summary_lines = []
                for act in self.action_log:
                    command = act['command']
                    status = "Tamamlandı" if "Hata:" not in act.get('result', '') else "Başarısız"
                    result = act.get('result', 'Sonuç yok.')
                    summary_lines.append(f"- Komut: {command} -> Durum: {status} -> Sonuç: {result}")
                completed_summary = "\n".join(summary_lines)
            
            context += "HAFIZA HATIRLATMASI: Sohbet geçmişi temizlendi. Göreve devam etmeden önce, işte son durum:\n"
            context += "-- SON YAPILAN İŞLEMLER --\n" + completed_summary + "\n\n"
        
        context += "### MEVCUR PROJE DURUMU ###\n"
        context += "-- YAPILANLAR --\n" + "\n".join(f"- {act['command']} -> Durum: {'Tamamlandı' if 'Hata:' not in act.get('result', '') else 'Başarısız'}" for act in self.action_log) + "\n\n"
        context += "-- MEVCUT DOSYA YAPISI --\n" + (file_structure if not file_structure.startswith("Hata:") else "Proje klasörü boş veya okunamadı.") + "\n"
        context += "####################\n"
        
        return context

    # YENİ: Durdurulan bir görevin hafızasını temizleme fonksiyonu
    def clear_memory_for_stopped_task(self):
        self.memory = []
        self.action_log = []
        print("Bilgi: Görev durdurulduğu için sohbet ve eylem geçmişi temizlendi.")
