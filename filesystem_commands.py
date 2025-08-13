# filesystem_commands.py
# Bu dosya, dosya sistemiyle ilgili tüm komutları içerir.
import os
import shutil
from datetime import datetime

class FileSystemCommands:
    def __init__(self, memory_manager):
        self.memory_manager = memory_manager
    
    def get_commands(self):
        return {
            "list_files_and_folders": self.list_files_and_folders,
            "create_folder": self.create_folder,
            "create_file": self.create_file,
            "read_file": self.read_file,
            "append_to_file": self.append_to_file,
            "delete_file": self.delete_file,
            "modify_file_lines": self.modify_file_lines,
            "move_file": self.move_file,
            "copy_file": self.copy_file,
        }
    
    def read_file(self, file_path):
        try:
            full_path = self.memory_manager._get_safe_project_path(file_path)
            with open(full_path, 'r', encoding='utf-8') as f:
                return f.read()
        except FileNotFoundError:
            return f"Hata: Dosya bulunamadı: {file_path}"
        except Exception as e:
            return f"Hata: Dosya okunamadı. {str(e)}"

    def create_file(self, file_path, content=None):
        try:
            full_path = self.memory_manager._get_safe_project_path(file_path)
            dir_name = os.path.dirname(full_path)
            if dir_name and not os.path.exists(dir_name):
                os.makedirs(dir_name)
                
            with open(full_path, 'w', encoding='utf-8') as f:
                if content:
                    f.write(content)
            return f"Dosya başarıyla oluşturuldu: {full_path}"
        except Exception as e:
            return f"Hata: Dosya oluşturulamadı. {str(e)}"

    def append_to_file(self, file_path, content):
        try:
            full_path = self.memory_manager._get_safe_project_path(file_path)
            with open(full_path, 'a', encoding='utf-8') as f:
                f.write(content)
            return f"Dosyaya başarıyla ekleme yapıldı: {full_path}"
        except Exception as e:
            return f"Hata: Dosyaya ekleme yapılamadı. {str(e)}"

    def create_folder(self, path):
        try:
            full_path = self.memory_manager._get_safe_project_path(path)
            os.makedirs(full_path, exist_ok=True)
            return f"Klasör başarıyla oluşturuldu: {full_path}"
        except Exception as e:
            return f"Hata: Klasör oluşturulamadı. {str(e)}"

    def delete_file(self, file_path):
        try:
            full_path = self.memory_manager._get_safe_project_path(file_path)
            os.remove(full_path)
            return f"Dosya başarıyla silindi: {file_path}"
        except FileNotFoundError:
            return f"Hata: Dosya bulunamadı: {file_path}"
        except Exception as e:
            return f"Hata: Dosya silinemedi. {str(e)}"
            
    def modify_file_lines(self, file_path, start_line, end_line, new_content):
        try:
            full_path = self.memory_manager._get_safe_project_path(file_path)
            start_line = int(start_line)
            end_line = int(end_line)

            if start_line > end_line or start_line < 1:
                return f"Hata: Geçersiz satır aralığı: {start_line}-{end_line}."

            start_index = start_line - 1
            
            with open(full_path, 'r', encoding='utf-8') as f:
                lines = f.readlines()

            if start_index >= len(lines):
                 return f"Hata: Başlangıç satırı ({start_line}) dosya uzunluğunu ({len(lines)}) aşıyor."

            pre_content = lines[:start_index]
            new_content_lines = [line + '\n' for line in new_content.splitlines()]
            post_content = lines[end_line:]

            final_lines = pre_content + new_content_lines + post_content

            with open(full_path, 'w', encoding='utf-8') as f:
                f.writelines(final_lines)
                
            return f"'{file_path}' dosyasının {start_line}-{end_line} satırları başarıyla güncellendi."
        except FileNotFoundError:
            return f"Hata: Dosya bulunamadı: {file_path}"
        except ValueError:
            return "Hata: Satır numaraları tam sayı olmalıdır."
        except Exception as e:
            return f"Hata: Dosya değiştirilirken beklenmedik bir sorun oluştu: {str(e)}"

    def list_files_and_folders(self, path=None):
        try:
            target_path = self.memory_manager.project_path
            if path and path != ".":
                target_path = self.memory_manager._get_safe_project_path(path)

            if not os.path.isdir(target_path):
                return f"Hata: Belirtilen yol bir klasör değil veya bulunamadı: {target_path}"

            items = os.listdir(target_path)
            if not items:
                return f"'{target_path}' klasörü boş."

            files = [item for item in items if os.path.isfile(os.path.join(target_path, item))]
            folders = [item for item in items if os.path.isdir(os.path.join(target_path, item))]

            result = f"'{target_path}' içeriği:\n"
            if folders:
                result += "Klasörler:\n" + "\n".join(f"- {folder}" for folder in folders) + "\n"
            if files:
                result += "Dosyalar:\n" + "\n".join(f"- {file}" for file in files) + "\n"
            
            return result.strip()
        except Exception as e:
            return f"Hata: Dosyalar listelenirken bir sorun oluştu: {str(e)}"

    def move_file(self, source, destination):
        try:
            full_source = self.memory_manager._get_safe_project_path(source)
            full_destination = self.memory_manager._get_safe_project_path(destination)
            shutil.move(full_source, full_destination)
            return f"Dosya başarıyla taşındı: {source} -> {destination}"
        except FileNotFoundError:
            return f"Hata: Kaynak dosya bulunamadı: {source}"
        except Exception as e:
            return f"Hata: Dosya taşınamadı. {str(e)}"

    def copy_file(self, source, destination):
        try:
            full_source = self.memory_manager._get_safe_project_path(source)
            full_destination = self.memory_manager._get_safe_project_path(destination)
            shutil.copy2(full_source, full_destination)
            return f"Dosya başarıyla kopyalandı: {source} -> {destination}"
        except FileNotFoundError:
            return f"Hata: Kaynak dosya bulunamadı: {source}"
        except Exception as e:
            return f"Hata: Dosya kopyalanamadı. {str(e)}"