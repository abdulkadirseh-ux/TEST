# command_executor.py
# Bu dosya, LLM'den gelen komutları alır ve ilgili modüllere yönlendirir.
import json
import re
from datetime import datetime

# Komut modüllerini içeri aktarıyoruz
from filesystem_commands import FileSystemCommands
from web_automation_commands import WebAutomationCommands
from system_control_commands import SystemControlCommands

class CommandExecutor:
    def __init__(self, memory_manager):
        # Bağımlılıkları enjekte et
        self.memory_manager = memory_manager
        self.commands_map = {}

    def register_commands(self, commands_dict):
        """Dışarıdan gelen komut sözlüğünü kendi komut haritasına ekler."""
        self.commands_map.update(commands_dict)

    def execute(self, command, params, message_queue):
        """
        Gelen komutu sözlükten bulur ve parametreleriyle birlikte çağırır.
        """
        self.memory_manager.action_log.append({"command": command, "parameters": params, "timestamp": datetime.now().isoformat()})

        # Komutun var olup olmadığını kontrol et
        if command in self.commands_map:
            func = self.commands_map[command]
            
            try:
                # Dinamik olarak metodu çağır
                # Metotların beklediği parametreleri doğrudan iletmek en güvenli yöntem
                if command in ["list_files_and_folders", "create_folder", "create_file", "read_file", "append_to_file", "delete_file", "modify_file_lines", "move_file", "copy_file", "web_page_screenshot"]:
                    result = func(**params)
                elif command in ["background_research", "deep_research_and_summarize", "selenium_open_and_search", "selenium_fill_and_submit"]:
                    result = func(**params, message_queue=message_queue)
                elif command == "run_shell_command":
                    # run_shell_command için cwd parametresini doğru şekilde ele al
                    params_copy = params.copy()
                    if 'cwd' not in params_copy:
                        params_copy['cwd'] = self.memory_manager.project_path
                    result = func(**params_copy, message_queue=message_queue)
                else:
                    result = func(**params)
                
                return result

            except Exception as e:
                # Hatanın daha spesifik olabilmesi için `e`'yi kullan
                return f"Hata: Komut '{command}' çalıştırılırken bir sorun oluştu. Detay: {str(e)}"
        else:
            return f"Hata: Bilinmeyen komut: {command}"

    def task_completed(self):
        return "Görev başarıyla tamamlandı."