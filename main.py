# main.py
# Bu dosya, uygulamanın başlangıç noktasıdır ve GUI'yi başlatır.
# Gerekli temel kütüphaneleri içeri aktarıyoruz.
import customtkinter
import pydirectinput
import psutil
try:
    import wmi
    WMI_AVAILABLE = True
except ImportError:
    WMI_AVAILABLE = False
    print("WMI kütüphanesi bulunamadı. GPU ve güç verileri gösterilemeyecek. 'pip install wmi' ile kurabilirsiniz.")

# Diğer modülleri içeri aktarıyoruz
from gui import MainApp

# Uygulamanın varsayılan görünüm modunu koyu (dark) olarak ayarlıyoruz.
customtkinter.set_appearance_mode("Dark")

# pydirectinput'un faresiz, sadece klavye modunda çalışması için
pydirectinput.FAILSAFE = False

if __name__ == "__main__":
    app = MainApp()
    app.mainloop()