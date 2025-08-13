# agent.py
# Bu dosya, AI ajanının ana mantığını ve diğer modüllerin orkestrasyonunu içerir.
import threading
import queue
import time
import json
import re
import requests
from datetime import datetime
import os
import sys
import locale
import subprocess
import urllib.parse
from memory_manager import MemoryManager
from command_executor import CommandExecutor
from system_prompt import SYSTEM_PROMPT_ACTION
from web_automation_commands import WebAutomationCommands
from system_control_commands import SystemControlCommands
from filesystem_commands import FileSystemCommands

# ==============================================================================
# VisionAndMemoryAgent Sınıfı: En ileri seviye mantığı içerir.
# ==============================================================================
class VisionAndMemoryAgent:
    def __init__(self):
        """
        AI agent'ın başlangıç ayarları.
        """
        self.lm_studio_url = "http://localhost:1234/v1/chat/completions"
        self.model_name = "google/gemma-3-12b"
        self.MAX_CONTEXT_WINDOW = 15000
        
        print("LM Studio API'si kullanılarak LLM ile bağlantı kuruluyor.")
        
        self.memory_manager = MemoryManager(self.MAX_CONTEXT_WINDOW)
        self.command_executor = CommandExecutor(self.memory_manager)

        self.last_known_error = None
        self.task_active = False
        self.last_failed_action = None
        # YENİ: Görev durumu için daha kapsamlı bir sözlük
        self.current_task_state = {"task": None, "state": "IDLE", "task_plan": None, "current_step_number": 0}
        self.stop_signal = False # YENİ: Durdurma sinyali için flag
        
        # SİSTEM PROMPT VE KOD REFERANSINI BAĞLAMA EKLEME
        self.initial_system_prompt = self._load_combined_prompt()

        self.fs_commands = FileSystemCommands(self.memory_manager)
        self.web_commands = WebAutomationCommands(self.memory_manager)
        self.sys_commands = SystemControlCommands(self.memory_manager)
        
        self.command_executor.register_commands({
            **self.fs_commands.get_commands(),
            **self.web_commands.get_commands(),
            **self.sys_commands.get_commands(),
            "task_completed": self.task_completed,
            "chat_response": self.chat_response,
            "run_python_code_in_project": self.run_python_code_in_project,
        })
        
        print("VisionAndMemoryAgent başlatıldı.")
    
    def _load_combined_prompt(self):
        """
        system_prompt.py ve kodlar.py içeriğini birleştirir.
        """
        prompt_content = SYSTEM_PROMPT_ACTION
        try:
            kodlar_py_path = os.path.join(os.getcwd(), 'kodlar.py')
            with open(kodlar_py_path, "r", encoding="utf-8") as f:
                kodlar_py_content = f.read()
            prompt_content += f"\n\n### KODLAMA VE KOMUT KILAVUZU (kodlar.py) ###\n{kodlar_py_content}\n#######################################\n"
        except FileNotFoundError:
            prompt_content += "\n\nUYARI: 'kodlar.py' referans dosyası bulunamadı. Lütfen kodlama kurallarına genel bilgine göre uy.\n"
        
        return prompt_content

    def run_python_code_in_project(self, code):
        """
        Verilen Python kodunu, aktif proje klasörünün içinde çalıştırır.
        """
        if not self.memory_manager.project_path:
            return "Hata: Aktif bir proje seçili değil. Bu komut sadece bir proje bağlamında çalışır."
        
        temp_script_path = os.path.join(self.memory_manager.project_path, "temp_agent_script.py")
        
        try:
            with open(temp_script_path, "w", encoding="utf-8") as f:
                f.write(code)
            
            result = subprocess.run(
                [sys.executable, temp_script_path],
                capture_output=True, text=True, timeout=60, check=True,
                encoding=locale.getpreferredencoding(),
                cwd=self.memory_manager.project_path
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            return f"Hata: Kod çalışırken hata oluştu. Çıktı: {e.stdout}\nHata Detayı (stderr): {e.stderr}"
        except Exception as e:
            return f"Beklenmedik hata: {str(e)}"
        finally:
            if os.path.exists(temp_script_path):
                os.remove(temp_script_path)

    def chat_response(self, **kwargs):
        return kwargs.get("text", "...")

    def task_completed(self, **kwargs):
        return "Görev başarıyla tamamlandı."

    def set_project(self, project_name):
        return self.memory_manager.set_project(project_name)

    def list_projects(self):
        return self.memory_manager.list_projects()

    def delete_project(self, project_name):
        return self.memory_manager.delete_project(project_name)
    
    def _parse_llm_response(self, full_response, message_queue):
        try:
            match = re.search(r'```json\s*(.*?)\s*```', full_response, re.DOTALL)
            if match:
                json_string = match.group(1)
                cleaned_json_string = self.memory_manager._clean_json_string(json_string)
                parsed_response = json.loads(cleaned_json_string)
                actions = parsed_response.get("actions", [])
                thought = parsed_response.get("thought", "")

                if len(actions) > 1:
                    log_message = f"UYARI: LLM birden fazla eylem döndürdü. Sadece ilk eylem işleniyor. Kural ihlali: {json.dumps(actions, ensure_ascii=False)}"
                    if message_queue:
                        message_queue.put(("agent_log", log_message))
                    actions = actions[:1]
                
                return actions, thought
            else:
                error_message = f"Hata: LLM yanıtında JSON bloğu bulunamadı. Yanıt: {full_response.strip()}"
                return [{"command": "error", "parameters": {"message": error_message}}], ""
        except (json.JSONDecodeError, ValueError) as e:
            error_message = f"Hata: LLM'den gelen yanıt işlenirken hata oluştu: {str(e)}\nTam yanıt: {full_response}"
            if message_queue:
                message_queue.put(("error", error_message))
            return [{"command": "error", "parameters": {"message": error_message}}], ""
            
    def call_llm(self, user_message, message_queue=None, system_prompt_to_use=None):
        relevant_knowledge = self.memory_manager.get_relevant_knowledge(user_message, self.last_known_error)
        knowledge_context = ""
        if relevant_knowledge:
            knowledge_context = "\n\n### Bilgi Bankası (Geçmiş Hatalar ve Doğru Çözümleri):\n"
            for entry in relevant_knowledge:
                successful_fix_message = entry.get('successful_fix', 'Çözüm bulunamadı.')
                knowledge_context += f"- **Problem:** `{json.dumps(entry.get('failed_action'))}` eylemi denendiğinde, `{entry.get('error_message')}` hatası alındı.\n"
                knowledge_context += f"- **Doğru Çözüm:** Bunun yerine şu eylem(ler) kullanılmalıdır: `{json.dumps(successful_fix_message)}`\n"
        
        final_system_prompt = (system_prompt_to_use or self.initial_system_prompt) + knowledge_context
        
        project_context = self.memory_manager._get_project_context()
        if self.memory_manager.project_path:
             project_context += f"\n-- AKTİF PROJE YOLU --\n{self.memory_manager.project_path}\n"
        final_system_prompt += project_context

        messages = [{"role": "system", "content": final_system_prompt}] + self.memory_manager.memory + [{"role": "user", "content": user_message}]

        payload = {"model": self.model_name, "messages": messages, "temperature": 0.2, "stream": True}

        if message_queue:
            message_queue.put(("llm_thought_log", "AI Agent eylem planı oluşturmak için düşünüyor..."))

        full_response = ""
        try:
            with requests.post(self.lm_studio_url, json=payload, stream=True, timeout=220) as response:
                response.raise_for_status()
                
                buffer = ""
                for chunk in response.iter_content(chunk_size=None):
                    buffer += chunk.decode('utf-8', errors='ignore')
                    
                    while '\n' in buffer:
                        line, buffer = buffer.split('\n', 1)
                        line = line.strip()
                        if line.startswith("data:"):
                            data = line[5:].strip()
                            if data == "[DONE]":
                                break
                            try:
                                chunk_json = json.loads(data)
                                content = chunk_json['choices'][0]['delta'].get('content', '')
                                if content:
                                    full_response += content
                                    if message_queue:
                                        message_queue.put(("llm_raw_stream", content))
                            except json.JSONDecodeError:
                                continue
            
            actions, thought = self._parse_llm_response(full_response, message_queue)

            if not actions and thought:
                self.memory_manager.memory.append({"role": "user", "content": user_message})
                self.memory_manager.memory.append({"role": "assistant", "content": full_response})
                self.memory_manager.save_project_state()
                if message_queue:
                    message_queue.put(("llm_thought_output_end", ""))
                return actions, thought

            if thought and message_queue:
                    message_queue.put(("llm_thought_log", f"Düşünce: {thought}\n"))

            self.memory_manager.memory.append({"role": "user", "content": user_message})
            self.memory_manager.memory.append({"role": "assistant", "content": full_response})
            self.memory_manager.save_project_state()

            if message_queue:
                message_queue.put(("llm_thought_output_end", ""))
                
            return actions, thought
        
        except requests.exceptions.RequestException as e:
            error_message = f"LM Studio API'sine bağlanırken hata oluştu: {str(e)}. LM Studio'nun çalışır durumda olduğundan ve doğru portta olduğunuzdan emin olun."
            if message_queue:
                message_queue.put(("error", error_message))
            return [{"command": "error", "parameters": {"message": error_message}}], ""
        except Exception as e:
            error_message = f"Yerel LLM eylem çağrısında hata oluştu: {str(e)}"
            if message_queue:
                message_queue.put(("error", error_message))
            return [{"command": "error", "parameters": {"message": error_message}}], ""

    def run_task_autonomously(self, user_message, message_queue=None):
        self.task_active = True
        main_goal = user_message
        
        consecutive_llm_error_count = 0 
        current_message_for_llm = main_goal
        
        # Actions değişkenine ilk değer ataması yap
        actions = []
        
        # Görev planlama ve uygulama ayrımı
        is_first_task_step = not any(msg.get('role') == 'assistant' and re.search(r'```json', msg.get('content','')) for msg in self.memory_manager.memory)
        
        # Eğer durdurma sinyali geldiyse ve kullanıcı devam et komutu verdiyse
        if "devam et" in user_message.lower() and self.current_task_state["state"] == "DURDURULDU":
            self.task_active = True
            self.current_task_state["state"] = "DEVAM EDİYOR"
            if message_queue:
                message_queue.put(("chat_response", "Göreve kaldığım yerden devam ediyorum."))
                # Pop-up'ı güncelle
                message_queue.put(("task_update", (self.current_task_state["task_plan"], self.current_task_state["current_step_number"], "Devam ediyor")))

            # Bir önceki eylemi tekrar dene
            last_failed_action = self.memory_manager.action_log[-1] if self.memory_manager.action_log else None
            if last_failed_action:
                actions.append(last_failed_action)
            
            # Bu durum için LLM'i tekrar çağırmaya gerek yok, direkt eylemi uygula
            # döngüye girmeden önce `actions` listesini hazırla
            if actions:
                action = actions[0]
                command = action.get("command")
                params = action.get("parameters", {})
                
                result = self.command_executor.execute(command, params, message_queue)

                if isinstance(result, str) and result.startswith("Hata:"):
                    self.last_failed_action = action
                    self.last_known_error = result
                    current_message_for_llm = f"Bu eylem `{json.dumps(action, ensure_ascii=False)}` denendi ve şu hata oluştu: {result}. Lütfen sorunu çözmek için yeni bir plan oluştur."
                else:
                    self.last_failed_action = None
                    self.last_known_error = None
                    short_success_message = f"Eylem `{command}` başarıyla tamamlandı. Devam ediliyor."
                    current_message_for_llm = f"Bu eylem `{json.dumps(action, ensure_ascii=False)}` başarıyla tamamlandı. Sonuç: {result}. Lütfen bir sonraki adıma geç."
                    if message_queue:
                        message_queue.put(("agent_log", short_success_message))
                        self.current_task_state["current_step_number"] += 1
                        message_queue.put(("task_update", (self.current_task_state["task_plan"], self.current_task_state["current_step_number"], "Devam ediyor")))
                actions = []
            
            # Devam et komutu işlendiği için artık bu döngüden çık
            # asıl döngüye girmek için `actions` listesi boş kalacak
            if self.task_active:
                current_message_for_llm = f"Önceki eylem başarıyla tamamlandı. Sıradaki adım için yeni bir eylem planı oluştur."
                actions, thought = self.call_llm(user_message=current_message_for_llm, message_queue=message_queue)
                
            
        elif is_first_task_step and 'selam' not in user_message.lower():
            # İlk adım: Görevi planla, actions'u boş bırak.
            initial_plan_prompt = f"Ana görev: '{main_goal}'. Bu görevi tamamlamak için izleyeceğim adımları detaylı bir şekilde numaralandırılmış bir liste olarak düşün ve sadece bu planı döndür. Eylem planı oluşturma."
            actions, thought = self.call_llm(user_message=initial_plan_prompt, message_queue=message_queue)
            
            # Bu aşamada actions boş olmalı, sadece planı düşünce alanına yazmalı.
            if thought:
                self.current_task_state["task_plan"] = thought
                self.current_task_state["task"] = main_goal
                if message_queue:
                    message_queue.put(("chat_response", f"İşte görev için planım:\n\n{self.current_task_state['task_plan']}"))
                
                # Planı sunduktan sonra, hemen ilk adımı uygulamaya başla
                self.current_task_state["current_step_number"] = 1
                plan_lines = self.current_task_state["task_plan"].splitlines()
                current_message_for_llm = f"Şimdi planımın {self.current_task_state['current_step_number']}. adımını uyguluyorum: {plan_lines[0].strip()}"
                
                # YENİ: Görev planını pop-up'a gönder
                if message_queue:
                    message_queue.put(("task_update", (self.current_task_state["task_plan"], self.current_task_state["current_step_number"], "Devam ediyor")))

                actions = []
            else:
                self.task_active = False
                if message_queue:
                    message_queue.put(("error", "Görev planı oluşturulamadı. Lütfen tekrar deneyin."))
                return
        
        # Eğer ilk mesaj "selam" ise veya sohbetse, döngüyü atla ve doğrudan yanıtla.
        elif is_first_task_step and 'selam' in user_message.lower():
            actions, thought = self.call_llm(user_message=current_message_for_llm, message_queue=message_queue)
            self.task_active = False
            if message_queue:
                message_queue.put(("chat_response", thought))
            return
            
        # Otomasyon döngüsü
        while self.task_active:
            # YENİ: Durdurma sinyalini kontrol et
            if self.stop_signal:
                self.task_active = False
                self.stop_signal = False
                self.current_task_state["state"] = "DURDURULDU"
                # YENİ: Durdurma durumunda hafızayı temizle
                if self.memory_manager._get_token_count(json.dumps(self.memory, ensure_ascii=False)) > self.MAX_CONTEXT_WINDOW * 0.75:
                    self.memory_manager.clear_memory_for_stopped_task()

                if message_queue:
                    message_queue.put(("stop_signal_received", "Görev durduruldu."))
                break

            # Hafıza yönetimi ve token kontrolü
            reminder_string = self.memory_manager._manage_context_window(current_message_for_llm, message_queue)
            if reminder_string:
                current_message_for_llm = reminder_string + "\n\n" + current_message_for_llm
            
            # Her eylemden sonra token bilgisini ekrana yazdır
            if message_queue:
                full_context_for_token_count = self.initial_system_prompt + self.memory_manager._get_project_context() + json.dumps(self.memory_manager.memory, ensure_ascii=False) + current_message_for_llm
                current_tokens = self.memory_manager._get_token_count(full_context_for_token_count)
                message_queue.put(("agent_log", f"Token sayımı: {int(current_tokens)} / {self.MAX_CONTEXT_WINDOW} ({int(current_tokens / self.MAX_CONTEXT_WINDOW * 100)}%)"))

            # Hata döngüsü kontrolü
            if consecutive_llm_error_count >= 5:
                if message_queue:
                    message_queue.put(("final_report", "Üst üste 5 hatalı yanıt alındı. Görev durduruldu. Lütfen daha açık talimatlar verin veya yeni bir görev başlatın."))
                self.task_active = False
                break

            if not actions:
                actions, thought = self.call_llm(user_message=current_message_for_llm, message_queue=message_queue)
                # Planın ilk adımı için özel durum: eğer ilk json boş actions ile dönüyorsa, sonraki adımda planı uygulamalıyız.
                if is_first_task_step and not actions:
                    current_task_plan = thought
                    self.current_task_state["current_step_number"] = 1
                    plan_lines = current_task_plan.splitlines()
                    current_message_for_llm = f"Şimdi planımın {self.current_task_state['current_step_number']}. adımını uyguluyorum: {plan_lines[0].strip()}"
                    actions, thought = self.call_llm(user_message=current_message_for_llm, message_queue=message_queue)

            if actions and actions[0].get("command") == "error":
                consecutive_llm_error_count += 1
                error_from_llm = actions[0].get("parameters", {}).get("message", "Bilinmeyen LLM yanıt hatası")
                current_message_for_llm = f"LLM'den bir hata yanıtı aldım: '{error_from_llm}'. Lütfen sorunu çözmek için yeni bir plan oluştur."
                actions = []
                time.sleep(1)
                continue
            
            consecutive_llm_error_count = 0
            
            if not actions and thought:
                # Sohbete geri dönme veya görev bitirme
                if message_queue:
                    message_queue.put(("chat_response", thought))
                self.task_active = False
                break
                
            if not actions:
                log_message = "LLM geçerli bir eylem planı üretmedi. Bu, bir hata olarak ele alınıyor."
                if message_queue: message_queue.put(("agent_log", log_message))
                error_message = "LLM'den geçerli bir eylem planı alınamadı. Yanıt, boş bir eylemler listesi içeriyor."
                self.last_failed_action = {"command": "none", "parameters": {}}
                self.last_known_error = error_message
                current_message_for_llm = (f"Bir eylem planı üretmedin. Lütfen sıradaki göreve odaklan. Önceki durum: {error_message}")
                actions = []
                time.sleep(1)
                continue
            
            action = actions[0]
            command = action.get("command")
            params = action.get("parameters", {})
            
            if command == "task_completed":
                self.task_active = False
                if message_queue:
                    message_queue.put(("final_report", params.get("message", "Görev tamamlandı.")))
                break
            elif command == "chat_response":
                self.task_active = False
                if message_queue:
                    message_queue.put(("chat_response", params.get("text", "...")))
                break
            
            result = self.command_executor.execute(command, params, message_queue)
            
            if self.memory_manager.action_log:
                self.memory_manager.action_log[-1]['result'] = result

            if isinstance(result, str) and result.startswith("Hata:"):
                self.last_failed_action = action
                self.last_known_error = result
                current_message_for_llm = f"Bu eylem `{json.dumps(action, ensure_ascii=False)}` denendi ve şu hata oluştu: {result}. Lütfen sorunu çözmek için yeni bir plan oluştur."
                
                # YENİ: Görev durumunu pop-up'a gönder
                if message_queue:
                    message_queue.put(("task_update", (self.current_task_state["task_plan"], self.current_task_state["current_step_number"], f"Hata: {result}")))

            else:
                self.last_failed_action = None
                self.last_known_error = None
                # Kısa ve öz bir mesaj oluştur
                short_success_message = f"Eylem `{command}` başarıyla tamamlandı. Devam ediliyor."
                current_message_for_llm = f"Bu eylem `{json.dumps(action, ensure_ascii=False)}` başarıyla tamamlandı. Sonuç: {result}. Lütfen bir sonraki adıma geç."
                
                # YENİ: Görev durumunu pop-up'a gönder
                if message_queue:
                    message_queue.put(("agent_log", short_success_message))
                    if self.current_task_state["task_plan"]:
                        self.current_task_state["current_step_number"] += 1
                        message_queue.put(("task_update", (self.current_task_state["task_plan"], self.current_task_state["current_step_number"], "Devam ediyor")))

            actions = []
            self.memory_manager.save_project_state()
