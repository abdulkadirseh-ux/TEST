# web_automation_commands.py
# Bu dosya, web tabanlı tüm otomasyon ve araştırma komutlarını içerir.
import threading
import time
import json
import urllib.parse
import tempfile
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.chrome.service import Service as ChromeService
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options

class WebAutomationCommands:
    def __init__(self, memory_manager):
        self.memory_manager = memory_manager
        self.driver = None

    def get_commands(self):
        return {
            "background_research": self.background_research,
            "deep_research_and_summarize": self.deep_research_and_summarize,
            "selenium_close": self.selenium_close,
            "selenium_open_and_search": self.selenium_open_and_search,
            "selenium_find_and_click_link": self.selenium_find_and_click_link,
            "selenium_read_page_content": self.selenium_read_page_content,
            "selenium_extract_links": self.selenium_extract_links,
            "selenium_extract_text": self.selenium_extract_text,
            "selenium_fill_and_submit": self.selenium_fill_and_submit,
            "web_page_screenshot": self.web_page_screenshot,
        }

    def _perform_selenium_research(self, query, message_queue=None):
        """
        Selenium kullanarak güvenilir bir şekilde araştırma yapan ana fonksiyon.
        """
        try:
            if message_queue: message_queue.put(("search_progress", f"'{query}' için tarayıcı başlatılıyor..."))
            
            self.selenium_open_and_search(search_query=query)
            
            if not self.driver:
                return "Hata: Selenium sürücüsü başlatılamadı."

            if message_queue: message_queue.put(("search_progress", "Arama sonuçlarındaki linkler okunuyor..."))
            time.sleep(2) # Linklerin tam olarak render olması için kısa bir bekleme

            link_elements = self.driver.find_elements(By.CSS_SELECTOR, 'a[data-testid="result-title-a"]')
            links = [el.get_attribute('href') for el in link_elements if el.get_attribute('href')]
            
            if not links:
                self.selenium_close()
                return "Hata: Arama sonuçlarında uygun link bulunamadı."

            all_content = ""
            if message_queue: message_queue.put(("search_progress", f"Bulunan {len(links[:3])} link ziyaret ediliyor..."))

            for i, link in enumerate(links[:3]):
                try:
                    if message_queue: message_queue.put(("search_progress", f"({i+1}/3) Ziyaret ediliyor..."))
                    self.driver.get(link)
                    WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                    
                    page_content = self.selenium_read_page_content()
                    if not page_content.startswith("Hata:"):
                        all_content += f"--- KAYNAK {i+1} ({link}) ---\n"
                        all_content += page_content + "\n\n"
                except Exception as e:
                    print(f"Link okunurken hata oluştu {link}: {e}")
                    if message_queue: message_queue.put(("search_progress", f"({i+1}/3) Hata: Sayfa okunamadı."))
                    continue
            
            self.selenium_close()
            if message_queue: message_queue.put(("search_progress", "Tarayıcı kapatıldı."))

            if not all_content:
                return "Hata: Ziyaret edilen sayfalardan içerik alınamadı."
            
            return all_content

        except Exception as e:
            self.selenium_close() # Hata durumunda bile tarayıcıyı kapat
            return f"Hata: Derin araştırma sırasında genel bir sorun oluştu: {e}"

    def deep_research_and_summarize(self, query, message_queue):
        """
        İnternet araştırması yapar ve işlem bitene kadar bekler.
        """
        print(f"Derin araştırma başlatıldı: '{query}'")
        all_content = self._perform_selenium_research(query, message_queue)

        if isinstance(all_content, str) and all_content.startswith("Hata:"):
            return all_content

        summary_prompt = f"Aşağıdaki metinleri analiz et ve '{query}' konusu hakkında kapsamlı bir özet oluştur:\n\n{all_content[:self.memory_manager.MAX_CONTEXT_WINDOW - 500]}"
        return f"Araştırma tamamlandı. Özetlenmesi gereken içerik:\n{summary_prompt}"

    def _background_research_task(self, query, message_queue):
        """
        Arka planda çalışan thread için araştırma görevini gerçekleştirir.
        """
        all_content = self._perform_selenium_research(query, message_queue)

        if isinstance(all_content, str) and all_content.startswith("Hata:"):
            message_queue.put(("search_finished", all_content))
            return

        summary_prompt = f"Aşağıdaki metinleri analiz et ve '{query}' konusu hakkında kapsamlı bir özet oluştur:\n\n{all_content[:self.memory_manager.MAX_CONTEXT_WINDOW - 500]}"
        final_message_for_llm = f"'{query}' hakkındaki arka plan araştırması tamamlandı. Lütfen aşağıdaki bilgileri özetle ve göreve devam et:\n\n{summary_prompt}"
        
        message_queue.put(("background_search_result", final_message_for_llm))
        message_queue.put(("search_finished", "Araştırma tamamlandı. Özet bekleniyor..."))

    def background_research(self, query, message_queue):
        """
        İnternet araştırmasını arka planda başlatır.
        """
        if not query:
            return "Hata: Araştırma yapmak için bir 'query' parametresi gereklidir."
        
        thread = threading.Thread(target=self._background_research_task, args=(query, message_queue))
        thread.start()
        
        return f"'{query}' konusu için arka plan araştırması başlatıldı. Gelişmeler pop-up penceresinde gösterilecek."

    def selenium_setup(self):
        if self.driver is None:
            try:
                options = Options()
                options.add_argument("--disable-blink-features=AutomationControlled")
                options.add_argument("--no-sandbox")
                options.add_argument("--disable-dev-shm-usage")
                options.add_argument("--ignore-certificate-errors")
                options.add_argument("--disable-gpu")
                options.add_argument("--log-level=3")
                options.add_argument("--start-maximized")
                options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
                options.add_experimental_option('useAutomationExtension', False)
                
                temp_profile_dir = tempfile.mkdtemp()
                options.add_argument(f"--user-data-dir={temp_profile_dir}")
                service = ChromeService(ChromeDriverManager().install())
                self.driver = webdriver.Chrome(service=service, options=options)
                self.driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            except Exception as e:
                print(f"Selenium başlatılırken hata oluştu: {e}")
                self.driver = None

    def selenium_open_and_search(self, url=None, search_query=None):
        self.selenium_setup()
        if not self.driver:
            return "Hata: Selenium sürücüsü başlatılamadı."

        if url:
            if not isinstance(url, str) or not url.strip().startswith(('http://', 'https://')):
                 return f"Hata: Geçersiz veya eksik URL parametresi alındı: '{url}'. Lütfen 'https://' ile başlayan tam bir adres belirtin."
            
            self.driver.get(url)
            WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            return f"URL '{url}' başarıyla açıldı."

        elif search_query:
            search_url = f"https://duckduckgo.com/?q={urllib.parse.quote_plus(search_query)}"
            self.driver.get(search_url)
            WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
            return f"URL belirtilmediği için '{search_query}' doğrudan DuckDuckGo'da arandı."
        
        else:
            return "Hata: Komut için ne 'url' ne de 'search_query' parametresi belirtildi."

    def selenium_find_and_click_link(self, link_text, xpath=None):
        if self.driver:
            try:
                if xpath:
                    link = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, xpath)))
                else:
                    link = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.PARTIAL_LINK_TEXT, link_text)))
                link.click()
                time.sleep(3)
                return f"Link başarıyla tıklandı: {link_text or xpath}"
            except Exception as e:
                return f"Link bulunamadı veya tıklanamadı: {e}"
        return "Selenium sürücüsü aktif değil."

    def selenium_read_page_content(self):
        if not self.driver:
            return "Hata: Selenium sürücüsü aktif değil."
        try:
            tags_to_read = self.driver.find_elements(By.CSS_SELECTOR, "p, h1, h2, h3, code, pre, span")
            content = " ".join([tag.text for tag in tags_to_read if tag.is_displayed()])
            return content[:4000]
        except Exception as e:
            return f"Hata: Sayfa içeriği okunurken bir sorun oluştu: {e}"

    def selenium_extract_links(self, selector):
        if not self.driver:
            return "Hata: Selenium sürücüsü aktif değil."
        try:
            elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
            links = [el.get_attribute('href') for el in elements if el.get_attribute('href')]
            return json.dumps(links, ensure_ascii=False, indent=2)
        except Exception as e:
            return f"Hata: Linkler çekilirken bir hata oluştu: {e}"

    def selenium_extract_text(self, selector):
        if self.driver:
            try:
                elements = self.driver.find_elements(By.CSS_SELECTOR, selector)
                data = [{"text": el.text, "tag": el.tag_name} for el in elements if el.text.strip()]
                return json.dumps(data, ensure_ascii=False, indent=4)
            except Exception as e:
                return f"Metin çekme sırasında hata oluştu: {e}"
        return "Selenium sürücüsü aktif değil."

    def selenium_fill_and_submit(self, url, element_id, text, message_queue):
        self.selenium_setup()
        if self.driver:
            self.driver.get(url)
            try:
                input_element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.ID, element_id)))
                input_element.send_keys(text)
                input_element.submit()
                time.sleep(3)
                return f"Form başarıyla dolduruldu ve gönderildi."
            except Exception as e:
                return f"Form doldurma veya gönderme sırasında hata oluştu: {e}"
        return "Selenium sürücüsü başlatılamadı."

    def web_page_screenshot(self, file_path):
        if self.driver:
            try:
                full_path = self.memory_manager._get_safe_project_path(file_path)
                self.driver.save_screenshot(full_path)
                return f"Ekran görüntüsü kaydedildi: {file_path}"
            except Exception as e:
                return f"Ekran görüntüsü kaydedilemedi. {str(e)}"
        return "Selenium sürücüsü aktif değil."
    
    def selenium_close(self):
        if self.driver:
            try:
                self.driver.quit()
                self.driver = None
                return "Selenium tarayıcısı başarıyla kapatıldı."
            except Exception as e:
                return f"Hata: Selenium tarayıcısı kapatılırken bir sorun oluştu: {e}"
        return "Selenium tarayıcısı zaten kapalı."
