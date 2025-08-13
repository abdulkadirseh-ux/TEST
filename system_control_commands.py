# system_control_commands.py
# Bu dosya, sistem kontrolü, klavye/fare, ekran görüntüsü ve shell komutlarını içerir.
import subprocess
import pydirectinput
from PIL import ImageGrab
import pytesseract
import json
import time
import os
import sys
from datetime import datetime
import locale
import sqlite3
import threading
import queue

class SystemControlCommands:
    def __init__(self, memory_manager):
        self.memory_manager = memory_manager
        try:
            pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
        except Exception:
            print("Tesseract yolu bulunamadı, ekran analizi komutları çalışmayabilir.")

    def get_commands(self):
        return {
            "open_application": self.open_application,
            "close_application": self.close_application,
            "run_shell_command": self.run_shell_command,
            "type_text": self.type_text,
            "press_key": self.press_key,
            "wait": self.wait,
            "analyze_screen_layout": self.analyze_screen_layout,
            "save_screenshot": self.save_screenshot,
            "run_python_code": self.run_python_code,
            "sqlite_execute": self.sqlite_execute,
        }

    def sqlite_execute(self, db_path, sql_command):
        """
        Belirtilen bir SQLite veritabanında bir SQL komutu çalıştırır.
        """
        try:
            full_db_path = self.memory_manager._get_safe_project_path(db_path)
            
            if not os.path.exists(full_db_path):
                return f"Hata: Veritabanı dosyası bulunamadı: {db_path}. Lütfen önce run_python_code_in_project ile veritabanını oluşturun."

            conn = sqlite3.connect(full_db_path)
            cursor = conn.cursor()
            cursor.execute(sql_command)
            
            if sql_command.strip().upper().startswith("SELECT"):
                results = cursor.fetchall()
                conn.close()
                return f"Sorgu başarıyla çalıştırıldı. Sonuçlar: {results}"
            else:
                conn.commit()
                conn.close()
                return f"SQL komutu '{sql_command[:30]}...' başarıyla çalıştırıldı."
        except sqlite3.Error as e:
            return f"Hata: SQLite hatası: {e}"
        except Exception as e:
            return f"Hata: Veritabanı işlemi sırasında beklenmedik bir sorun oluştu: {str(e)}"

    def open_application(self, **kwargs):
        app_name = kwargs.get("name")
        if not app_name:
            return "Hata: 'open_application' komutu için 'name' parametresi gereklidir."
        
        try:
            subprocess.Popen(app_name, shell=True)
            time.sleep(2)
            return f"Uygulama açıldı: {app_name}"
        except FileNotFoundError:
            return f"Hata: '{app_name}' uygulaması bulunamadı. Lütfen tam dosya adını veya sistem yolunda kayıtlı bir program adını deneyin."
        except Exception as e:
            return f"Hata: Uygulama başlatılırken beklenmeyen bir sorun oluştu: {str(e)}"

    def close_application(self, process_name):
        os.system(f"taskkill /f /im {process_name}")
        time.sleep(1)
        return f"Uygulama kapatıldı: {process_name}"

    def run_shell_command(self, command, cwd=None, message_queue=None):
        """
        Bir terminal/shell komutunu çalıştırır ve çıktıyı anlık olarak bir mesaj kuyruğuna gönderir.
        cwd belirtilmezse, varsayılan olarak aktif proje dizinini kullanır.
        """
        full_output = []
        def read_output(pipe, q):
            for line in iter(pipe.readline, ''):
                q.put(line)
            pipe.close()

        try:
            effective_cwd = None
            if cwd:
                effective_cwd = self.memory_manager._get_safe_project_path(cwd)
            elif self.memory_manager.project_path:
                effective_cwd = self.memory_manager.project_path
            
            process = subprocess.Popen(
                command, 
                shell=True, 
                cwd=effective_cwd,
                stdout=subprocess.PIPE, 
                stderr=subprocess.PIPE, 
                text=True, 
                encoding=locale.getpreferredencoding()
            )
            
            output_queue = queue.Queue()
            output_thread = threading.Thread(target=read_output, args=(process.stdout, output_queue))
            output_thread.start()

            while output_thread.is_alive() or not output_queue.empty():
                try:
                    line = output_queue.get_nowait()
                    full_output.append(line.strip())
                    if message_queue:
                        message_queue.put(("code_output", line.strip()))
                except queue.Empty:
                    time.sleep(0.1)

            stderr = process.stderr.read()
            process.wait()

            if process.returncode != 0:
                error_output = stderr.strip()
                if message_queue:
                    message_queue.put(("code_output", f"Hata: Komut çalıştırılırken bir sorun oluştu. Detay: {error_output}"))
                return f"Hata: Komut çalıştırılırken bir sorun oluştu. Detay: {error_output}"

            output_str = '\n'.join(full_output).strip()
            return f"Komut '{command}' başarıyla çalıştırıldı. Çıktı: {output_str}"
        except Exception as e:
            if message_queue:
                message_queue.put(("code_output", f"Hata: Komut başlatılamadı. {str(e)}"))
            return f"Hata: Komut başlatılamadı. {str(e)}"

    def type_text(self, text):
        pydirectinput.typewrite(text, interval=0.01)
        return f"Metin yazıldı: '{text[:30]}...'"

    def press_key(self, key):
        pydirectinput.press(key)
        return f"Tuşa basıldı: {key}"

    def mouse_move(self, x, y):
        pydirectinput.moveTo(x, y, duration=0.2)
        return f"Fare {x},{y} konumuna taşındı."

    def mouse_click(self, button="left"):
        pydirectinput.click(button=button)
        return f"Farenin '{button}' tuşuna basıldı."

    def analyze_screen_layout(self):
        try:
            screenshot = ImageGrab.grab()
            ocr_data = pytesseract.image_to_data(screenshot, lang='tur', output_type=pytesseract.Output.DICT)
            
            elements = []
            num_items = len(ocr_data['text'])
            
            for i in range(num_items):
                if int(ocr_data['conf'][i]) > 60 and ocr_data['text'][i].strip() != "":
                    element = {
                        "text": ocr_data['text'][i],
                        "left": ocr_data['left'][i],
                        "top": ocr_data['top'][i],
                        "width": ocr_data['width'][i],
                        "height": ocr_data['height'][i]
                    }
                    elements.append(element)
            
            return json.dumps(elements, ensure_ascii=False, indent=2)
            
        except Exception as e:
            return f"Hata: Ekran düzeni analizi başarısız oldu. {str(e)}"
    
    def save_screenshot(self, file_path=None):
        try:
            if file_path is None:
                if not self.memory_manager.project_name:
                    return "Hata: Aktif bir proje yok ve dosya yolu belirtilmedi."
                
                screenshots_dir = os.path.join(self.memory_manager.project_path, 'screenshots')
                os.makedirs(screenshots_dir, exist_ok=True)
                
                timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
                file_path = os.path.join(screenshots_dir, f"screenshot_{timestamp}.png")
            else:
                file_path = self.memory_manager._get_safe_project_path(file_path)

            screenshot = ImageGrab.grab()
            screenshot.save(file_path)
            return f"Ekran görüntüsü başarıyla kaydedildi: {file_path}"
        except Exception as e:
            return f"Hata: Ekran görüntüsü kaydedilemedi. {str(e)}"

    def run_python_code(self, code):
        try:
            with open("temp_script.py", "w", encoding="utf-8") as f:
                f.write(code)
            
            result = subprocess.run([sys.executable, "temp_script.py"], capture_output=True, text=True, timeout=30, check=True, encoding=locale.getpreferredencoding())
            os.remove("temp_script.py")
            return f"Komut başarıyla çalıştırıldı. Çıktı: {result.stdout.strip()}"
        except FileNotFoundError:
            return "Hata: Python yorumlayıcısı bulunamadı."
        except subprocess.CalledProcessError as e:
            return f"Hata: Kod çalışırken hata oluştu. Çıktı: {e.stdout.strip()}\\nHata Detayı (stderr): {e.stderr.strip()}"
        except subprocess.TimeoutExpired:
            return "Hata: Kod çalışırken zaman aşımına uğradı."
        except Exception as e:
            return f"Beklenmedik hata: {str(e)}"
    
    def wait(self, seconds):
        try:
            s = int(seconds)
            time.sleep(s)
            return f"{s} saniye beklendi."
        except (ValueError, TypeError):
            return "Hata: 'seconds' parametresi bir tam sayı olmalıdır."