import re
import os
import random
import json
import requests
import uuid
import time
from faker import Faker
from rich.console import Console
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit
from requests.exceptions import RequestException

# ============================================================
# KONFIGURASI
# ============================================================
APP_NAME = "Facebook Creator Tool"
VERSION = "1.0.0"

console = Console()
fake = Faker("en_US")  # Inisialisasi Faker lokasi US

# ============================================================
# UTILS & UI HELPER
# ============================================================
def save_debug(response, filename="debug.txt"):
    with open(filename, "w", encoding="utf-8") as f:
        f.write(f"STATUS: {response.status_code}\n")
        f.write(f"URL: {response.url}\n")
        f.write("=" * 80 + "\n")
        f.write("REQUEST HEADERS\n")
        f.write("=" * 80 + "\n")
        for key, value in response.request.headers.items():
            f.write(f"{key}: {value}\n")

        f.write("\n" + "=" * 80 + "\n")
        f.write("RESPONSE HEADERS\n")
        f.write("=" * 80 + "\n")
        for key, value in response.headers.items():
            f.write(f"{key}: {value}\n")

        f.write("\n" + "=" * 80 + "\n")
        f.write("RESPONSE BODY\n")
        f.write("=" * 80 + "\n")
        f.write(response.text)

    print(f"[+] Debug saved: {filename}")

def load_proxy(filename="proxy.txt"):
    if not os.path.exists(filename):
        raise FileNotFoundError(
            f"File {filename} tidak ditemukan."
        )

    with open(filename, "r", encoding="utf-8") as f:
        lines = [
            line.strip()
            for line in f
            if line.strip() and not line.strip().startswith("#")
        ]

    if not lines:
        raise ValueError("proxy.txt kosong.")

    raw_proxy = random.choice(lines)

    try:
        host_port, auth = raw_proxy.split("@", 1)
        host, port = host_port.rsplit(":", 1)
        username, password = auth.split(":", 1)

        if not host or not port.isdigit():
            raise ValueError("Host atau port tidak valid.")

        if not username or not password:
            raise ValueError("Username atau password kosong.")

        proxy_url = (
            f"http://{username}:{password}@{host}:{port}"
        )

        return {
            "http": proxy_url,
            "https": proxy_url
        }

    except ValueError as e:
        raise ValueError(
            f"Format proxy salah: {raw_proxy.split('@')[0]}@***"
        ) from e

def set_proxy(session, enabled=False, filename="proxy.txt"):
    if not enabled:
        session.proxies.clear()
        print_log("Proxy OFF", "info")
        return True

    try:
        proxies = load_proxy(filename)
        session.proxies.update(proxies)

        print_log("Proxy berhasil dikonfigurasi.", "success")
        return True

    except (ValueError, OSError) as e:
        session.proxies.clear()
        print_log(f"Proxy error: {e}", "error")
        return False

def get_proxy_ip(session):
    try:
        response = session.get(
            "https://api.ipify.org?format=json",
            timeout=15
        )
        response.raise_for_status()

        ip = response.json().get("ip")

        if ip:
            print_log(f"Proxy IP: {ip}", "success")
            return ip

        print_log("IP tidak ditemukan.", "warning")
        return None

    except requests.RequestException as e:
        print_log(f"Gagal memeriksa IP proxy: {e}", "error")
        return None

def clear():
    """Clear layar terminal."""
    os.system("cls" if os.name == "nt" else "clear")

def print_header():
    """Menampilkan header aplikasi."""
    clear()
    console.print(f"[bold magenta]∞ {APP_NAME}[/bold magenta] [dim]v{VERSION}[/dim]")
    console.print("[dim]----------------------------------------[/dim]")
    print_tree_item("Author", "PUKIMAX")
    print_tree_item("Tool", "Reg Mentahan")
    print_tree_item("Type", "Unlimited")
    print_tree_item("Action", "CTRL + C Untuk Exit", is_last=True)
    console.print()

def print_log(message: str, level: str = "info"):
    
    styles = {
        "info": ("[cyan][*][/cyan]", "white"),
        "success": ("[bold green][+][/bold green]", "green"),
        "warning": ("[bold yellow][!][/bold yellow]", "yellow"),
        "error": ("[bold red][!][/bold red]", "red"),
    }
    prefix, color = styles.get(level.lower(), ("[*]", "white"))
    console.print(f"{prefix} [{color}]{message}[/{color}]")

def print_tree_item(label: str, value: str, is_last: bool = False):
    """Menampilkan item berformat pohon/hirarki."""
    prefix = "╰─" if is_last else "├─"
    console.print(f" [dim]{prefix}[/dim] [bold green]{label:<12}[/bold green]: {value}")

def loading_status(status_text: str = "Processing..."):
    """Fungsi helper untuk membuat konteks loading spinner."""
    return console.status(f"[bold cyan]{status_text}", spinner="dots")

# ============================================================
#  LOGIKAE
# ============================================================
def create_session() -> requests.Session:
    """Membuat session HTTP dengan Header User-Agent kustom."""
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Dalvik/1.6.0 (Linux; U; Android 4.1.2; GT-I8260 Build/JZO54K)_[FBAN/EMA;FBLC/en_GB;FBAV/616.337.336.336.111;]",
        # "Accept": "text/html,application/json",
        "Accept-Language": "en-GB,en;q=0.9",
        # "Connection": "keep-alive"
    })
    # session.verify = True
    return session

def extract_tokens(html_content: str) -> tuple[str, str]:
    """Mengekstrak token DTSG dan LSD dari HTML menggunakan Regex."""
    dtsg_match = re.search(r'"dtsg"\s*:\s*\{\s*"token"\s*:\s*"([^"]+)"', html_content)
    lsd_match = re.search(r'\[\s*"LSD"\s*,\s*\[\]\s*,\s*\{\s*"token"\s*:\s*"([^"]+)"', html_content)
    bkv_match = re.search(r'versioning_id\s*:\s*"([^"]+)"',html_content)


    dtsg = dtsg_match.group(1) if dtsg_match else ""
    lsd = lsd_match.group(1) if lsd_match else ""
    bkv = bkv_match.group(1) if bkv_match else None
    return dtsg, lsd, bkv

def save_result_to_file(uid, phone, password, cookies_str, filename=None):
    """
    Menyimpan data terstruktur ke file dengan format:
    UID|NOMOR|PASSWORD|COOKIES
    """
    
    if not filename:
        today_date = datetime.now().strftime("%Y-%m-%d")
        filename = f"result_{today_date}.txt"

    
    line_data = f"{uid}|{phone}|{password}|{cookies_str}\n"

    try:
        
        with open(filename, "a", encoding="utf-8") as f:
            f.write(line_data)
        print(f"[+] Data berhasil disimpan ke {filename}")
    except IOError as e:
        print(f"[!] Gagal menyimpan data ke file: {e}")

def random_iron_ua():
    versions = [
        "131.0.6650.0",
        "132.0.6700.0",
        "133.0.6750.0",
        "134.0.6800.0",
        "135.0.6850.0",
    ]

    version = random.choice(versions)

    return {
        "User-Agent": (
            f"Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            f"AppleWebKit/537.36 (KHTML, like Gecko) "
            f"Chrome/{version} Iron Safari/537.36"
        ),
        "Accept-Language": (
            "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7"
        )
    }

def upload_cover(session, uid, fb_dtsg, lsd):
            """Mengunggah foto cover menggunakan payload Comet Desktop (Fix Deep Link)"""
            path_cover = "cover_photos"
            if not os.path.exists(path_cover):
                os.makedirs(path_cover)
                console.print(f"[bold warning][!] Folder {path_cover} kosong. Isi gambar dulu![/]")
                return

            photos = [f for f in os.listdir(path_cover) if f.endswith(('.jpg', '.jpeg', '.png'))]
            if not photos: return

            selected_photo = os.path.join(path_cover, random.choice(photos))
            console.print(f"[info][*][/] Memulai proses upload cover: [white]{os.path.basename(selected_photo)}[/]")

            try:
                ua1 = 'Mozilla/5.0 (Linux; U; Android 2.3.5; nl-nl; GT-I9001 Build/GINGERBREAD) AppleWebKit/533.1 (KHTML, like Gecko) Version/4.0 Mobile Safari/533.1'


                session.headers.update({
                    "User-Agent": ua1
                })
                res_profile = session.get(f"https://www.facebook.com/profile.php?id={uid}")
                save_debug(res_profile)

                html = res_profile.text
                
                def find_val(pattern, text, default="0"):
                    match = re.search(pattern, text)
                    return match.group(1) if match else default

                rev = find_val(r'client_revision":(\d+)', html, "1035512120")
                hsi = find_val(r'hsi":"(\d+)"', html, "7534491199008773258")
                spin_r = find_val(r'__spin_r":(\d+)', html, "1035512120")
                spin_t = find_val(r'__spin_t":(\d+)', html, str(int(time.time())))

                # 2. Setup Headers & Params (WAJIB Desktop UA)
                
                
                params = {
                    'profile_id': uid, 'photo_source': '57', 'av': uid,
                    '__user': uid, '__a': '1', '__req': '2m',
                    '__hs': '20303.HYP:comet_pkg.2.1...0', 'dpr': '1',
                    '__ccg': 'EXCELLENT', '__rev': rev, '__hsi': hsi,
                    '__comet_req': '15', 'fb_dtsg': fb_dtsg, 'jazoest': '25474',
                    'lsd': lsd, '__spin_r': spin_r, '__spin_b': 'trunk', '__spin_t': spin_t
                }

                upload_headers = {
                    'Accept': '*/*',
                    'Origin': 'https://www.facebook.com',
                    'Referer': f'https://www.facebook.com/profile.php?id={uid}',
                    'X-FB-LSD': lsd,
                    'X-ASBD-ID': '129477',
                    'Sec-Fetch-Dest': 'empty', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Site': 'same-origin',
                    'User-Agent': "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
                }

                # 3. Kirim Binary File
                with open(selected_photo, 'rb') as img_file:
                    files = {'file': (os.path.basename(selected_photo), img_file, 'image/jpeg')}
                    res_upload = session.post(
                        "https://www.facebook.com/profile/cover/comet_upload/",
                        params=params, files=files, headers=upload_headers, timeout=60
                    )


                if res_upload.status_code == 200:
                    res_text = res_upload.text
                    cover_photo_id = None
                    
                    # --- LOGIKA EKSTRAKSI ID MULTI-FORMAT ---
                    if "fblite://" in res_text:
                        # Ekstrak dari Deep Link (Kasus kamu)
                        # Mencari ID setelah profile_id atau fbid di URL encoded string
                        match = re.search(r'profile_id(?:%2522%25253A|%22%3A)(\d+)', res_text)
                        if not match:
                            match = re.search(r'fbid(?:%2522%25253A|%22%3A)(\d+)', res_text)
                        
                        if match:
                            cover_photo_id = match.group(1)
                            console.print(f"[yellow][!] Berhasil Bypass Deep Link. ID: {cover_photo_id}[/]")
                    else:
                        # Ekstrak dari JSON Normal
                        try:
                            clean_json = res_text.replace('for (;;);', '')
                            data = json.loads(clean_json)
                            cover_photo_id = data.get("fbid") or data.get("payload", {}).get("fbid")
                        except:
                            pass

                    # 4. Tahap Mutasi (Konfirmasi)
                    if cover_photo_id:
                        console.print(f"[info][*][/] Foto terunggah. ID: [white]{cover_photo_id}[/]. Mengonfirmasi...")
                        
                        mutation_payload = {
                            'av': uid, '__user': uid, '__a': '1', '__req': 'o',
                            '__hs': '20531.HYP:comet_pkg.2.1...0', 'dpr': '1',
                            '__rev': rev, '__comet_req': '1', 'fb_dtsg': fb_dtsg,
                            'jazoest': '21880', 'lsd': lsd,
                            'fb_api_caller_class': 'RelayModern',
                            'fb_api_req_friendly_name': 'ProfileCometCoverPhotoUpdateMutation',
                            'variables': json.dumps({
                                "input": {
                                    "attribution_id_v2": f"ProfileCometTimelineListViewRoot.react,comet.profile.timeline.list,via_cold_start,{int(time.time()*1000)},800550,190055527696468,,",
                                    "cover_photo_id": str(cover_photo_id),
                                    "focus": {"x": 0.5, "y": 0.5},
                                    "target_user_id": str(uid),
                                    "actor_id": str(uid),
                                    "client_mutation_id": "1"
                                },
                                "scale": 1,
                                "contextualProfileContext": None
                            }),
                            'server_timestamps': 'true',
                            'doc_id': '31388044007461211'
                        }

                        res_mutation = session.post(
                            "https://www.facebook.com/api/graphql/",
                            data=mutation_payload,
                            headers={**upload_headers, 'Content-Type': 'application/x-www-form-urlencoded', 'X-FB-Friendly-Name': 'ProfileCometCoverPhotoUpdateMutation'}
                        )

                        if "user_update_cover_photo" in res_mutation.text:
                            console.print("[bold success][✓] Cover Profil Berhasil Diperbarui![/]")
                        else:
                            console.print("[bold error][×] Gagal pada tahap mutasi konfirmasi.")

                    else:
                        console.print(f"[bold red][×] ID Foto tidak ditemukan dalam respon FB.")
                else:
                    console.print(f"[bold error][×] Gagal Upload. HTTP {res_upload.status_code}")

            except Exception as e:
                console.print(f"[bold red][!][/] Error Sistem Upload: {e}")

def check_account_status(uid):
    """Mengecek status berdasarkan respons API."""
    try:
        check_url = f"https://graph.facebook.com/{uid}/picture?redirect=false"
        response = requests.get(check_url, timeout=10)
        response.raise_for_status()

        res = response.json()

        if "data" in res:
            data_img = res.get("data", {})

            if data_img.get("height") and data_img.get("width"):
                return (
                    f"LIVE (Aktif) [{data_img['width']}x{data_img['height']}]",
                    "bold green"
                )

            return "CHECKPOINT (No Image Data)", "bold red"

        return "DIE / BANNED", "bold red"

    except requests.exceptions.Timeout:
        return "ERROR CHECK (Timeout)", "yellow"

    except requests.exceptions.RequestException:
        return "ERROR CHECK (Request)", "yellow"

    except ValueError:
        return "ERROR CHECK (Invalid JSON)", "yellow"

    except Exception as e:
        print(f"[ERROR] {type(e).__name__}: {e}")
        return "ERROR CHECK", "yellow"

# ============================================================
# MAIN PROGRAM
# ============================================================
def daftar(count: int , PW):
    # print_header()
    console.print(f"[bold yellow]=== [ Akun Ke-{count} ] ===[/bold yellow]")
    password = PW
    session = None
    try:
        
        # 1. Mengambil Halaman Pendaftaran
        with loading_status("Menyiapkan Pendaftaran..."):
            session = create_session()
            if set_proxy(session, False):
                get_proxy_ip(session)
            response = session.get("https://limited.facebook.com/reg", timeout=20)
            response.raise_for_status()

        # 2. Input Email / Generasi No HP Otomatis
        # random_phone = fake.phone_number()
        email_input = console.input(f"[bold cyan] Email/No HP : [/bold cyan]").strip()
        email = email_input if email_input else None
        nama_depan = ""
        nama_belakang = ""



        if email:
            # 3. Ekstraksi Token
            with loading_status("Menganalisis Form & Extract Token..."):
                dtsg, lsd, bkv = extract_tokens(response.text)


            # 4. Menyiapkan Payload Data Pendaftaran
            user_info = {
                "fb_dtsg": dtsg,
                "lsd": lsd,
                "firstname": fake.first_name_female() +' '+ fake.last_name_female(),
                "lastname": '',
                "reg_email__": email,
                "reg_passwd__": password,
                "sex": "1",  # 1 = Perempuan, 2 = Laki-laki
                "birthday_day": str(random.randint(1, 28)),
                "birthday_month": str(random.randint(1, 12)),
                "birthday_year": str(random.randint(1995, 2002))
            }

            # 5. Tampilkan Ringkasan Data
            

            console.print()

            # 6. Kirim Form Pendaftaran (POST)
            with loading_status("Mendaftarkan akun..."):
                # set_proxy(session, True)
                reg_response = session.post("https://limited.facebook.com/reg/submit", data=user_info, timeout=20)
            if reg_response.status_code == 200:
                print_log("Request pendaftaran selesai dikirim.", "success")
                


            cookies_dict = session.cookies.get_dict()
            cookies_str = "; ".join(
                f"{key}={value}" for key, value in cookies_dict.items()
            )
            uid =cookies_dict.get("c_user")

            if uid:
                print_log(f"Sesi Berhasil! UID: {uid}", "success")
                print_log("Data Pendaftaran Berhasil Dibuat:", "success")
                print_tree_item("Nama", f"{user_info['firstname']} {user_info['lastname']}")
                print_tree_item("Kontak", user_info["reg_email__"])
                print_tree_item("Password", user_info["reg_passwd__"])
                print_tree_item("TTL", f"{user_info['birthday_day']}-{user_info['birthday_month']}-{user_info['birthday_year']}")
                print_tree_item("UID", uid, is_last=True)
                pr = session.get("https://m.facebook.com/confirmemail.php", timeout=20)
                dtsg, lsd, bkv = extract_tokens(pr.text)

                if not bkv:
                    print_log("Gagal mengambil bkv token.", "warning")
                    return

                URL_RESEND = "https://m.facebook.com/async/wbloks/fetch/?appid=com.bloks.www.bloks.caa.reg.resend_confirmation.async&type=action&__bkv="+bkv

                RESEND_PARAMS = {
                    "params": json.dumps({
                        "server_params": {
                            "reg_info": json.dumps({
                                "first_name": nama_depan,
                                "last_name": nama_belakang,
                                "full_name": nama_depan + " " + nama_belakang,
                                "contactpoint": email,
                                "contactpoint_type": "phone",
                                "gender": 1,
                                "user_id": uid,
                                "is_preform": True,
                                "should_show_error_msg": True,
                                "screen_visited": ["CAA_REG_CONFIRMATION_SCREEN"],
                                "should_show_spi_before_conf": True,
                                "ig_footer_variant": "control",
                            }),
                            "flow_info": json.dumps({
                                "flow_name": "new_to_family_fb_default",
                                "flow_type": "ntf"
                            }),
                            "current_step": 10,
                            "INTERNAL__latency_qpl_marker_id": 36707139,
                            "INTERNAL__latency_qpl_instance_id": "181879539700000",
                            "waterfall_id": str(uuid.uuid4()),
                            "is_platform_login": 0,
                            "is_from_logged_in_switcher": 0,
                            "is_from_logged_out": 0,
                            "access_flow_version": "pre_mt_behavior",
                            "login_surface": "unknown"
                        },
                        "client_input_params": {
                            "device_id": "",
                            "cloud_trust_token": None,
                            "network_bssid": None,
                            "lois_settings": {"lois_token": ""},
                            "aac": ""
                        }
                    })
                }
                
                RESEND_PAYLOAD = {
                    "__user": uid,
                    "__a": "1",
                    "__req": "5",
                    "__hs": "20725.BP:mnonjs_pkg.2.0...0",
                    "dpr": "1.5",
                    "__ccg": "EXCELLENT",
                    "__rev": "1048745628",
                    "__s": ":11hu12:wpbvx2",
                    "__hsi": "7690979990131209755",
                    "__dyn": "1KQdAG1mws8-t0BBBwa22i5U4e1FwKwSwMxW0Horx67o1g8hw23E52q1ew2io0D24o1sE522G0pS0H83bw4FwmE2ewnE2Lx-220n6azo7u0zE2ZwrU6C2-0le0iS2eU2dwde0UE",
                    "fb_dtsg": dtsg,
                    "jazoest": "25476",
                    "lsd": lsd,
                    "__jssesw": "1",
                    "params": RESEND_PARAMS["params"]
                }

                if set_proxy(session, True):
                    get_proxy_ip(session)
                console.print()
                for i in range(5):
                    try:
                        print_log(f"Resend Code {i + 1}/5", "info")
                        response = session.post(URL_RESEND, data=RESEND_PAYLOAD, timeout=50)
                        print_log(f"Status: {response.status_code}", "info")
                    except requests.exceptions.ReadTimeout:
                        print_log("Read timeout pada proxy.", "warning")
                    except requests.exceptions.ProxyError as e:
                        print_log(f"Proxy error: {e}", "error")
                    except requests.exceptions.RequestException as e:
                        print_log(f"Request error: {e}", "error")

                otp_code = console.input("[bold yellow] ➔ [/] Masukkan Kode OTP: ")
                if otp_code:
                    if set_proxy(session, False):
                        get_proxy_ip(session)
                    res_conf = session.get("https://m.facebook.com/confirmemail.php", timeout=15)

                    html = res_conf.text
                    def ex(p, t): 
                        match = re.search(p, t)
                        return match.group(1) if match else None
                                
                        
                    meta = {
                            "bloks_version": ex(r'versioningID:"(.*?)"', html) or "1",
                            "revision": ex(r'client_revision["\']\s*:\s*(\d+)', html) or "1000",
                            "hsi": ex(r'hsi["\']\s*:\s*["\'](\d+)["\']', html),
                            "fb_dtsg": ex(r'"dtsg":\{"token":"(.*?)"', html) or ex(r'name="fb_dtsg" value="(.*?)"', html),
                            "lsd": ex(r'\["LSD"\s*,\s*\[\]\s*,\s*\{"token":"(.*?)"\}', html) or "AVp",
                            "hs": ex(r'haste_session":"(.*?)"', html) or "1"
                        }

                    CONFRIM_HEADER = {
                        "Accept": "application/json, text/plain, */*",
                        "Accept-Encoding": "gzip, deflate, br, zstd",
                        "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
                        "Content-Type": "application/x-www-form-urlencoded",
                        "Origin": "https://www.facebook.com",
                        "Priority": "u=1, i",
                        "Referer": "https://www.facebook.com/friends/suggestions",

                        "Sec-CH-Prefers-Color-Scheme": "light",
                        "Sec-CH-UA": '"Chromium";v="133", "Not(A:Brand";v="99"',
                        "Sec-CH-UA-Full-Version-List": '"Chromium";v="133.0.6750.0", "Not(A:Brand";v="99.0.0.0"',
                        "Sec-CH-UA-Mobile": "?0",
                        "Sec-CH-UA-Model": '""',
                        "Sec-CH-UA-Platform": '"Windows"',
                        "Sec-CH-UA-Platform-Version": '"8.0.0"',

                        "Sec-Fetch-Dest": "empty",
                        "Sec-Fetch-Mode": "cors",
                        "Sec-Fetch-Site": "same-origin",

                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Iron Safari/537.36",

                        "X-ASBD-ID": "359341",
                        "X-FB-Entry-Nonce": "hmXi34zG",
                        "X-FB-Friendly-Name": "useCAAFBConfirmationFormSubmitMutation",
                        "X-FB-LSD": meta["lsd"],
                    }

                    CONFRIM_PAYLOAD = {
                        "av": uid,
                        "__user": uid,
                        "__a": "1",
                        "__req": "1",
                        "__hs": meta["hs"],
                        "dpr": "1",
                        "__ccg": "EXCELLENT",
                        "__rev": meta["revision"],
                        "__s": "b01zkd:hy1k4c:t2pnq3",
                        "__hsi": meta["hsi"],
                        "__dyn": "7xe6E5q1QyUbFp41twpUnwgU29zEdEc8co2qwJw5ux609vCwjE0AC0yE7i0n24oaEd86a3a1YwBgao6C0Mo2swaO4U2zxe2GewbS361qw8Xxm16wa-0raazo7u0zE2ZwrU6qE15E6O0M8S1uGp1yU5N90HwtU1fEhw5yw28UdoS0DU6K",
                        "__csr": "gJ6SwD_sJ89NcATWsGilZFmKAyOkGEJqn8Yyj8y8vf9bnqsJ-aOrrEyjGYCBmnz7chGXtutiNqiGiZ7huhCCpIGAFdfKZTxhaGhbm8CVV8gDxlFfCdx6iax6UG7HwiUy4okxG5ohK2GbyUuBwgEtK3KVUa9J4F0hk4o29xe0n6E11U1dE6O1Aw4_wgE3Sxu2e0R89Emw4Ux60gC1LzUf8-0lG2G2u05zU0cxC040800Mkm04E6024iag2LwdC02-t00o_o",
                        "__hsdp": "g9kL16hhU8agB14hIwdkim64OqjyF5jUoxa32hxlwp81D2032C01wuwe-058U03Ezw0wKw2EU07lu",
                        "__hblp": "01L60iC02va09Lw2bU0jQw3rE3Lw2xU0FK1ew1hi0f9w2EU05cK02s603CS3a2u1tG0Co0F-1Iw1i60azw338723y0Qo09UU0bMo0Oy",
                        "__sjsp": "g9kL16n4j0wF2k4h6O0Rh9ooj9FeaAlfxy4Ec965m1Aw6s80cao",
                        "__comet_req": "102",
                        "fb_dtsg": meta["fb_dtsg"],
                        "jazoest": "25438",
                        "lsd": meta["lsd"],
                        "__spin_r": "1058514841",
                        "__spin_b": "trunk",
                        "__spin_t": "1796973083",
                        "qpl_active_flow_ids": "250360002,516759801",
                        "fb_api_caller_class": "RelayModern",
                        "fb_api_req_friendly_name": "useCAAFBConfirmationFormSubmitMutation",
                        "server_timestamps": "true",

                        "variables": json.dumps({
                            "input": {
                                "actor_id": uid,
                                "client_mutation_id": bkv,
                                "conf_code": {
                                    "sensitive_string_value": otp_code
                                },
                                "ig_reg_data": None,
                                "machine_id": None
                            }
                        }, separators=(",", ":")),

                        "doc_id": "24050931851170558",

                        "fb_api_analytics_tags": json.dumps(
                            ["qpl_active_flow_ids=250360002,516759801"],
                            separators=(",", ":")
                        )
                    }
                    session.headers.update(random_iron_ua())
                    CONFRIM_RES = session.post("https://www.facebook.com/api/graphql/",headers=CONFRIM_HEADER,data=CONFRIM_PAYLOAD,allow_redirects=False)
                    print_log(CONFRIM_RES.status_code,"info")
                    print_log(f"Check Account : {check_account_status(uid)}")
                    save_result_to_file(uid,email,password,cookies_str )
                    session.close()
                else:
                    print_log('Tanpa Verif', "warning")   
                    print_log(f"Check Account : {check_account_status(uid)}")
                    save_result_to_file(uid,email,password,cookies_str,filename="result_mentah.txt" )
                
            else:
                print_log("Sesi belum terbentuk atau memerlukan verifikasi tambahan.", "warning") 
                session.close()

            
            
    except requests.RequestException as err:
        print_log(f"Terjadi kesalahan koneksi: {err}", "error")

    except (OSError, ValueError) as err:
        print_log(f"Kesalahan konfigurasi: {err}", "error")
        
    finally:
        if session is not None:
            session.close()
        

def main():
    clear()
    PW = console.input(f"[bold yellow]MASUKAN PASSWORD :[bold yellow]")
    print_header()
    account_counter = 1

   
    while True:
        daftar(account_counter,PW)

        account_counter += 1

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        console.print("\n[bold red]Program dihentikan oleh pengguna.[/bold red]")
