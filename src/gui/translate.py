"""
CloudChecker Pro — Localization Engine
Provides a centralized translation system for multi-language support.
Standardizes on Azerbaijani as the default locale, with Turkish and English fallbacks.
"""

# ─── Translation Data ──────────────────────────────────────────────────────
# Dictionary-based mapping for all UI labels, button text, and descriptions.
TRANSLATIONS = {
    "az": {
        "nav_dashboard": "Panel",
        "nav_wordlist": "Siyahı",
        "nav_proxy": "Proksilər",
        "nav_tokens": "Tokenlər",
        "nav_settings": "Tənzimləmələr",
        "nav_logs": "Loglar",
        
        "dash_header": "Əsas Panel",
        "dash_eta": "ETA: --:--:--",
        "dash_ready": "Başlamağa hazırdır.",
        "dash_proxy_health": "Proksi Vəziyyəti:",
        "dash_active": "Aktiv",
        "dash_jailed": "Cəzalı",
        "dash_dead": "Ölü",
        "dash_available": "Mövcud",
        "dash_taken": "Götürülüb",
        "dash_rps": "Sürət (RPS)",
        "dash_elapsed": "Müddət",
        "dash_live_attempts": "⚡ Canlı İzləmə",
        "dash_available_hits": "💎 Tapılanlar",
        "dash_btn_start": "▶ BAŞLAT (Ctrl+R)",
        "dash_btn_stop": "■ DAYANDIR (Ctrl+Q)",
        "dash_btn_reset": "🔄 SIFIRLA",
        
        "word_header": "Siyahı Meneceri",
        "word_gen_rules": "🎲 İSTİFADƏÇİ ADI YARATMA QAYDALARI",
        "word_letters": "Hərflər (a-z)",
        "word_digits": "Rəqəmlər (0-9)",
        "word_dot": "Nöqtə (.)",
        "word_underscore": "Alt xətt (_)",
        "word_length": "Uzunluq:",
        "word_custom": "Xüsusi Simvollar:",
        "word_btn_regen": "SİYAHINI YENİLƏ",
        "word_status_header": "📋 SİYAHI STATUSU",
        
        "proxy_header": "Proksi Meneceri",
        "proxy_import_desc": "Proksiləri aşağıdakı sahəyə daxil edin (host:port və ya user:pass@host:port formatında):",
        "proxy_btn_import": "DAXİL ET",
        "proxy_btn_check": "HAMISINI YOXLA",
        "proxy_btn_cleanup": "ÖLÜLƏRİ SİL",
        "proxy_btn_dedup": "TƏKRARLARI SİL",
        "proxy_status_header": "🌐 CANLI PROKSİ STATUSU",
        
        "tok_header": "Token Meneceri",
        "tok_import_desc": "Tokenləri aşağıya daxil edin (Hər sətirdə 1 ədəd):",
        "tok_btn_import": "TOKUNLƏRİ YADDA SAXLA",
        "tok_status_header": "🔑 EKLEDIĞINIZ TOKENLƏR",
        
        "set_header": "Tənzimləmələr",
        "set_scan_perf": "🔍 SKANER VƏ PERFORMANS",
        "set_concurrent": "Eşzamanlılıq",
        "set_timeout": "Taymaut (s)",
        "set_delay": "Gecikmə (Rate)",
        "set_sys_app": "🔔 SİSTEM VƏ TƏTBİQ",
        "set_webhook": "Discord Webhook (istəyə bağlı)",
        "set_token": "Discord Tokenu (Auto-Claim)",
        "set_autoclaim": "Avtomatik Hesab Alma (Auto-Claim)",
        "set_notif": "Massaüstü Bildirişlər",
        "set_language": "Dil (Language):",
        "set_theme": "Mövzu:",
        "set_btn_save": "YADDA SAXLA VƏ TƏTBİQ ET",
        "set_profiles": "📂 KONFİQURASİYA PROFİLLƏRİ",
        
        "desc_concurrent": "Eyni anda atılan istək sayı. Təhlükəsizlik üçün 4-10 arası tövsiyə olunur.",
        "desc_timeout": "Proksidən cavab gözləmə müddəti. Çox az olsa proksilər 'ölü' sayıla bilər.",
        "desc_delay": "Hər istək arasındakı gecikmə. Sürətli skan üçün 0.1, təhlükəsizlik üçün 0.5+.",
        "desc_length": "Yaradılacaq istifadəçi adlarının simvol sayı.",
        "desc_token": "Hesabı avtomatik almaq üçün istifadə olunacaq hesabın tokeni.",
        "desc_autoclaim": "Boş ad tapılan kimi dərhal daxil edilən tokenlə həmin adı götürər.",
        "msg_reset_confirm": "Bütün skan gedişatını sıfırlamaq istədiyinizə əminsiniz?\nBu əməliyyat geri qaytarıla bilməz.",
    },
    "tr": {
        "nav_dashboard": "Panel",
        "nav_wordlist": "Liste",
        "nav_proxy": "Proxyler",
        "nav_tokens": "Tokenler",
        "nav_settings": "Ayarlar",
        "nav_logs": "Loglar",
        
        "dash_header": "Ana Panel",
        "dash_ready": "Başlamaya hazır.",
        "dash_proxy_health": "Proxy Sağlığı:",
        "dash_active": "Aktif",
        "dash_jailed": "Cezalı",
        "dash_dead": "Ölü",
        "dash_available": "Uygun",
        "dash_taken": "Alınmış",
        "dash_rps": "Hız (RPS)",
        "dash_elapsed": "Süre",
        "dash_live_attempts": "⚡ Canlı İzleme",
        "dash_available_hits": "💎 Bulunanlar",
        "dash_btn_start": "▶ BAŞLAT (Ctrl+R)",
        "dash_btn_stop": "■ DURDUR (Ctrl+Q)",
        "dash_btn_reset": "🔄 SIFIRLA",
        
        "word_header": "Kelime Listesi Yöneticisi",
        "word_gen_rules": "🎲 KULLANICI ADI OLUŞTURMA KURALLARI",
        "word_letters": "Harfler (a-z)",
        "word_digits": "Rakamlar (0-9)",
        "word_dot": "Nokta (.)",
        "word_underscore": "Alt Çizgi (_)",
        "word_length": "Uzunluk:",
        "word_custom": "Özel Karakterler:",
        "word_btn_regen": "LİSTEYİ YENİLE",
        "word_status_header": "📋 LİSTE DURUMU",
        
        "proxy_header": "Proxy Yöneticisi",
        "proxy_import_desc": "Proxyleri buraya girin (host:port veya user:pass@host:port):",
        "proxy_btn_import": "İÇE AKTAR",
        "proxy_btn_check": "HEPSİNİ KONTROL ET",
        "proxy_btn_cleanup": "ÖLÜLERİ SİL",
        "proxy_btn_dedup": "TEKRARLARI SİL",
        "proxy_status_header": "🌐 CANLI PROXY DURUMU",
        
        "tok_header": "Token Yöneticisi",
        "tok_import_desc": "Tokenleri aşağıya girin (Her satıra 1 adet):",
        "tok_btn_import": "TOKENLERİ KAYDET",
        "tok_status_header": "🔑 EKLENEN TOKENLER",
        
        "set_header": "Ayarlar",
        "set_scan_perf": "🔍 TARAYICI VE PERFORMANS",
        "set_concurrent": "Eşzamanlılık",
        "set_timeout": "Zaman Aşımı (s)",
        "set_delay": "Gecikme (Rate)",
        "set_sys_app": "🔔 SİSTEM VE UYGULAMA",
        "set_webhook": "Discord Webhook (isteğe bağlı)",
        "set_token": "Discord Tokenu (Auto-Claim)",
        "set_autoclaim": "Otomatik Hesap Alma (Auto-Claim)",
        "set_notif": "Masaüstü Bildirimleri",
        "set_language": "Dil (Language):",
        "set_theme": "Tema:",
        "set_btn_save": "KAYDET VE UYGULA",
        "set_profiles": "📂 KONFİGÜRASYON PROFİLLERİ",
        
        "desc_concurrent": "Aynı anda atılan istek sayısı. Güvenlik için 4-10 arası önerilir.",
        "desc_timeout": "Proxy'den cevap bekleme süresi. Çok kısa olması proxyleri 'ölü' sayabilir.",
        "desc_delay": "İstekler arası saniye bazında gecikme. 0.1 hızlı, 0.5+ güvenli tarama sağlar.",
        "desc_length": "Oluşturulacak kullanıcı adlarının karakter sayısı.",
        "desc_token": "Hesabı otomatik almak için kullanılacak olan hesabın tokeni.",
        "desc_autoclaim": "Boş kullanıcı adı bulunduğunda anında girilen token ile o hesabı kapar.",
        "msg_reset_confirm": "Tüm tarama ilerlemesini sıfırlamak istediğinizden emin misiniz?\nBu işlem geri alınamaz.",
    },
    "en": {
        "nav_dashboard": "Dashboard",
        "nav_wordlist": "Wordlist",
        "nav_proxy": "Proxies",
        "nav_tokens": "Tokens",
        "nav_settings": "Settings",
        "nav_logs": "Logs",
        
        "dash_header": "Main Dashboard",
        "dash_ready": "Ready to start.",
        "dash_proxy_health": "Proxy Health:",
        "dash_active": "Active",
        "dash_jailed": "Jailed",
        "dash_dead": "Dead",
        "dash_available": "Available",
        "dash_taken": "Taken",
        "dash_rps": "Speed (RPS)",
        "dash_elapsed": "Elapsed",
        "dash_live_attempts": "⚡ Live Attempts",
        "dash_available_hits": "💎 Found Hits",
        "dash_btn_start": "▶ START SCAN (Ctrl+R)",
        "dash_btn_stop": "■ STOP (Ctrl+Q)",
        "dash_btn_reset": "🔄 RESET PROGRESS",
        
        "word_header": "Wordlist Manager",
        "word_gen_rules": "🎲 GENERATION RULES",
        "word_letters": "Letters (a-z)",
        "word_digits": "Digits (0-9)",
        "word_dot": "Dots (.)",
        "word_underscore": "Underscores (_)",
        "word_length": "Length:",
        "word_custom": "Custom Chars:",
        "word_btn_regen": "REGENERATE LIST",
        "word_status_header": "📋 LIST STATUS",
        
        "proxy_header": "Proxy Manager",
        "proxy_import_desc": "Paste proxies below (host:port or user:pass@host:port):",
        "proxy_btn_import": "IMPORT",
        "proxy_btn_check": "CHECK ALL",
        "proxy_btn_cleanup": "REMOVE DEAD",
        "proxy_btn_dedup": "REMOVE DUPLICATES",
        "proxy_status_header": "🌐 LIVE PROXY STATUS",
        
        "tok_header": "Token Manager",
        "tok_import_desc": "Paste tokens below (one per line):",
        "tok_btn_import": "SAVE TOKENS",
        "tok_status_header": "🔑 ACTIVE TOKENS",

        "set_header": "Settings",
        "set_scan_perf": "🔍 SCANNER & PERFORMANCE",
        "set_concurrent": "Concurrency",
        "set_timeout": "Timeout (s)",
        "set_delay": "Rate Delay",
        "set_sys_app": "🔔 SYSTEM & APP",
        "set_webhook": "Discord Webhook (optional)",
        "set_token": "Discord Token (Auto-Claim)",
        "set_autoclaim": "Auto-Claim Found Names",
        "set_notif": "Desktop Notifications",
        "set_language": "Language:",
        "set_theme": "Theme:",
        "set_btn_save": "SAVE & APPLY",
        "set_profiles": "📂 CONFIGURATION PROFILES",
        
        "desc_concurrent": "Number of requests thrown at the same time. Recommendation: 4-10.",
        "desc_timeout": "Max time to wait for a proxy. Too low may cause false 'Dead' reports.",
        "desc_delay": "Sleep between requests. 0.1 is fast, 0.5+ is very secure/stealthy.",
        "desc_length": "Number of characters for generated usernames.",
        "desc_token": "The Discord account token that will be used to claim the found username.",
        "desc_autoclaim": "Instantly attempts to claim the username using the provided token when a hit is found.",
        "msg_reset_confirm": "Are you sure you want to clear all scan progress?\nThis cannot be undone.",
    }
}


class Translator:
    """
    Localization controller.
    Facilitates on-the-fly language switching and dictionary-based lookups.
    """

    def __init__(self, lang="az"):
        self.lang = lang if lang in TRANSLATIONS else "az"
        self._map = TRANSLATIONS[self.lang]

    def set_lang(self, lang):
        """Switches the active locale dictionary."""
        if lang in TRANSLATIONS:
            self.lang = lang
            self._map = TRANSLATIONS[lang]

    def get(self, key, default=None):
        """
        Retrieves a translated string for the given key.
        Returns the key itself as a fallback to prevent UI breakage.
        """
        return self._map.get(key, default or key)


# ─── Global Translator Instance ──────────────────────────────────────────
# Used by all panels to retrieve localized labels.
tr = Translator("az")
