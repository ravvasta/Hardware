from machine import Pin, PWM
import time
import math
import sys
import uselect

# =====================================================================
# 1. KONFIGURASI PIN MOTOR (PWM 1000 Hz) & ENCODER ANTI-DRIFT
# =====================================================================
p0 = Pin(26, Pin.OUT)
p0.value(1)

PWM_FREQ = 1000

BALIK_ARAH_MOTOR = True
BALIK_ARAH_REL   = False
BALIK_ARAH_SWING = False  # Ubah True / ketik 'invsw' jika arah dorong swing-up terbalik

if BALIK_ARAH_MOTOR:
    pwm_kiri  = PWM(Pin(22), freq=PWM_FREQ)
    pwm_kanan = PWM(Pin(23), freq=PWM_FREQ)
else:
    pwm_kiri  = PWM(Pin(23), freq=PWM_FREQ)
    pwm_kanan = PWM(Pin(22), freq=PWM_FREQ)

pwm_kiri.duty_u16(0)
pwm_kanan.duty_u16(0)

USE_HW_ENCODER = False
ticks_pendulum = 0
ticks_rail = 0

try:
    from machine import Encoder
    hw_enc_pend = Encoder(0, Pin(39, Pin.IN), Pin(36, Pin.IN), phases=4, filter_ns=1000)
    hw_enc_rail = Encoder(1, Pin(32, Pin.IN, Pin.PULL_UP), Pin(33, Pin.IN, Pin.PULL_UP), phases=4, filter_ns=1000)
    USE_HW_ENCODER = True
    print("[INFO] Menggunakan Hardware PCNT Encoder ESP32.")
except ImportError:
    print("[INFO] Menggunakan Software Full-Edge Quadrature.")
    enc_pend_a = Pin(36, Pin.IN)
    enc_pend_b = Pin(39, Pin.IN)
    enc_rail_a = Pin(32, Pin.IN, Pin.PULL_UP)
    enc_rail_b = Pin(33, Pin.IN, Pin.PULL_UP)

    def isr_pend_2edge(pin):
        global ticks_pendulum
        if enc_pend_a.value() == enc_pend_b.value():
            ticks_pendulum -= 1
        else:
            ticks_pendulum += 1

    def isr_rail_2edge(pin):
        global ticks_rail
        if enc_rail_a.value() == enc_rail_b.value():
            ticks_rail -= 1
        else:
            ticks_rail += 1

    BOTH = Pin.IRQ_RISING | Pin.IRQ_FALLING
    enc_pend_a.irq(trigger=BOTH, handler=isr_pend_2edge)
    enc_rail_a.irq(trigger=BOTH, handler=isr_rail_2edge)

def baca_ticks():
    if USE_HW_ENCODER:
        return (hw_enc_pend.value() / 4.0), (hw_enc_rail.value() / 4.0)
    return (ticks_pendulum / 2.0), (ticks_rail / 2.0)

def reset_encoder():
    global ticks_pendulum, ticks_rail
    if USE_HW_ENCODER:
        hw_enc_pend.value(0)
        hw_enc_rail.value(0)
    else:
        ticks_pendulum = 0
        ticks_rail = 0


# =====================================================================
# 2. DEADBAND MOTOR (1000 Hz) + ANTI-PLUGGING (TERBUKTI STABIL)
# =====================================================================
MAX_DUTY       = 65535
DEADBAND_KANAN = 54500  # Tuning: dbr
DEADBAND_KIRI  = 55500  # Tuning: dbl
V_BRAKE_ZERO   = 0.06   # 6.0 cm/s anti-plugging brake (tuning: vb)
U_DEADZONE     = 0.03
U_RAMP         = 0.04


# =====================================================================
# 3. PARAMETER KENDALI BALANCE (ZERO-LOCK) & PHASE-ALIGNED SWING-UP
# =====================================================================
PPR_PENDULUM    = 1000.0
PPR_RAIL        = 760.0
KELILING_PULLEY = 0.13
G_GRAV          = 9.81

DT_US = 5000            # 200 Hz (5 ms)

# --- MODE SISTEM ---
MODE_IDLE    = 0
MODE_SWINGUP = 1
MODE_BALANCE = 2
mode         = MODE_IDLE

# --- PARAMETER AUTO-ENGAGE MANUAL (SAAT DIANGKAT TANGAN DI MODE IDLE) ---
SUDUT_ENGAGE   = 0.05   # ~2.9 derajat
KEC_SUDUT_ENG  = 0.40   # rad/s
POSISI_ENGAGE  = 0.025  # +-2.5 cm
KEC_REL_ENGAGE = 0.025  # < 2.5 cm/s
ENGAGE_TICKS   = 15     # 75 ms

# --- PARAMETER SWITCHING SWING-UP -> BALANCE ---
SUDUT_CATCH    = 0.25   # ~14.3 derajat
KEC_CATCH      = 4.0    # Maks kecepatan sudut (rad/s) saat tangkap
POS_CATCH_MAX  = 0.095  # Batas posisi kereta (9.5 cm) agar transisi tidak di tepi rel

# --- PARAMETER SWING-UP SELARAS ARAH PENDULUM ---
L_EFF          = 0.40   # Panjang efektif pendulum J/(m*l) dalam meter (tuning: leff)
KE_SWING       = 8.5    # Gain pompa energi selaras arah pendulum (tuning: ke)
U_SWING_MAX    = 7.5    # Batas tegangan pompa energi (Volt) (tuning: usw)
KP_SWING_CART  = 12.0   # Pegas pemusat posisi kereta (tuning: kpsw)
KD_SWING_CART  = 6.5    # Redaman kecepatan kereta (tuning: kdsw)
R_SWING_CENTER = 0.0    # Pusat rel (0.0 m)
POS_GUARD_EDGE = 0.085  # Ambang waspada tepi rel (8.5 cm)
KICK_U         = 4.5    # Tegangan hentakan awal (Volt)
KICK_TICKS_DEF = 14     # Durasi hentakan awal: 14 x 5 ms = 70 ms
kick_ticks     = 0

# --- BATAS PENGAMAN (SAFETY CUTOFF) ---
SUDUT_BATAS  = 0.42     # ~24 derajat cutoff jatuh (mode BALANCE)
POSISI_BATAS = 0.115    # 11.5 cm cutoff ujung rel
U_MAX        = 12.0

W_VEL_FILTER = 35.0

prev_sudut  = -math.pi
prev_posisi = 0.0
x2_vel      = 0.0
x4_vel      = 0.0

# --- PARAMETER PENGUNCI POSISI 0.0 cm (MODE BALANCE) ---
r_posisi     = 0.0
x5_pos_int   = 0.0
U_POS_MAX    = 4.0
INT_MAX      = 0.40
INT_DEADZONE = 0.003

# Gain Balance terbaik terakhir
K = [-110.0, -13.5, -15.0, -13.5, -0.4]

DEFAULT_OFFSET = 0.0
sudut_offset   = DEFAULT_OFFSET

show_telemetry = True
engage_count   = 0
E_norm         = -2.0


# =====================================================================
# 4. FUNGSI MOTOR (ANTI-PLUGGING), SWING SELARAS ARAH & SERIAL TUNING
# =====================================================================
def gerakkan_motor(u, kec_kereta=0.0):
    abs_u = abs(u)
    if abs_u < U_DEADZONE:
        pwm_kiri.duty_u16(0)
        pwm_kanan.duty_u16(0)
        return

    db = DEADBAND_KANAN if u > 0 else DEADBAND_KIRI

    if (u * kec_kereta) < 0.0 and V_BRAKE_ZERO > 0.0:
        faktor = max(0.0, 1.0 - (abs(kec_kereta) / V_BRAKE_ZERO))
        db_eff = int(db * faktor)
    else:
        db_eff = db

    if abs_u < U_RAMP:
        duty = int((abs_u / U_RAMP) * db_eff)
    else:
        rasio = min(1.0, (abs_u - U_RAMP) / (U_MAX - U_RAMP))
        duty = int(db_eff + rasio * (MAX_DUTY - db_eff))

    duty = max(0, min(MAX_DUTY, duty))

    if u > 0:
        pwm_kiri.duty_u16(0)
        pwm_kanan.duty_u16(duty)
    else:
        pwm_kiri.duty_u16(duty)
        pwm_kanan.duty_u16(0)

def hitung_aksi_swingup(theta, dtheta, pos, dpos, e_norm, sisa_kick):
    """
    Menghitung aksi swing-up yang selaras dengan arah ayunan pendulum (dtheta & cos(theta)):
    1. Kick-start awal singkat untuk memulai ayunan dari posisi diam.
    2. Dorongan energi selaras fase ayunan pendulum (dengan peluruhan dekat puncak).
    3. Pemusatan kereta yang tidak memotong ayunan di tengah rel, namun menguat di tepi rel.
    """
    arah_sw = -1.0 if BALIK_ARAH_SWING else 1.0

    if sisa_kick > 0:
        u_kick = arah_sw * (-KICK_U if sisa_kick > (KICK_TICKS_DEF // 2) else KICK_U)
        return max(-U_MAX, min(U_MAX, u_kick)), sisa_kick - 1

    # Selaraskan dorongan dengan arah ayunan pendulum:
    # Saat e_norm < 0 (energi kurang), u_energy mendorong searah (e_norm * dtheta * cos(theta))
    if e_norm > -0.25:
        skala_energi = 0.25
    elif e_norm > -0.60:
        skala_energi = 0.65
    else:
        skala_energi = 1.0

    u_energy = arah_sw * skala_energi * (KE_SWING * e_norm * dtheta * math.cos(theta))
    u_energy = max(-U_SWING_MAX, min(U_SWING_MAX, u_energy))

    dekat_tepi = abs(pos) > POS_GUARD_EDGE
    if dekat_tepi:
        # Di tepi rel: tarik kereta kembali ke tengah & redam pompa energi
        u_center = -KP_SWING_CART * 1.8 * (pos - R_SWING_CENTER) - KD_SWING_CART * 1.4 * dpos
        u_center = max(-6.0, min(6.0, u_center))
        u_total = max(-U_MAX, min(U_MAX, 0.25 * u_energy + u_center))
    else:
        # Di area tengah/menengah: biarkan pompa energi selaras arah pendulum mendominasi,
        # beri pemusatan lembut agar kereta tidak menyimpang berlebih
        u_center = -KP_SWING_CART * 0.4 * (pos - R_SWING_CENTER) - KD_SWING_CART * 0.6 * dpos
        u_center = max(-2.5, min(2.5, u_center))
        u_total = max(-U_MAX, min(U_MAX, u_energy + u_center))

    return u_total, 0

spoll = uselect.poll()
spoll.register(sys.stdin, uselect.POLLIN)
cmd_buffer = ""

def cek_input_tuning():
    global cmd_buffer, K, prev_sudut, prev_posisi, x2_vel, x4_vel, x5_pos_int, r_posisi, sudut_offset
    global DEADBAND_KANAN, DEADBAND_KIRI, V_BRAKE_ZERO, W_VEL_FILTER, U_POS_MAX
    global L_EFF, KE_SWING, U_SWING_MAX, KP_SWING_CART, KD_SWING_CART, BALIK_ARAH_SWING
    global show_telemetry, mode, engage_count, kick_ticks

    while spoll.poll(0):
        char = sys.stdin.read(1)
        if char in ('\n', '\r'):
            line = cmd_buffer.strip().lower()
            cmd_buffer = ""
            if not line:
                continue
            parts = line.split()
            cmd = parts[0]
            try:
                if cmd == 's':
                    mode = MODE_SWINGUP
                    kick_ticks = KICK_TICKS_DEF
                    x5_pos_int = 0.0
                    engage_count = 0
                    print("\n>>> [SWING-UP MULAI] Memompa energi selaras arah pendulum... (ketik 'x' untuk stop) <<<")
                    return
                elif cmd == 'x':
                    mode = MODE_IDLE
                    kick_ticks = 0
                    engage_count = 0
                    x5_pos_int = 0.0
                    gerakkan_motor(0.0, 0.0)
                    print("\n>>> [STOP -> IDLE] Motor dimatikan. <<<")
                    return
                elif cmd == 'invsw':
                    BALIK_ARAH_SWING = not BALIK_ARAH_SWING
                    print(f"\n>>> [SWING ARAH] BALIK_ARAH_SWING = {BALIK_ARAH_SWING} <<<")
                    return
                elif cmd == 'ke':
                    KE_SWING = max(0.1, float(parts[1]))
                elif cmd == 'usw':
                    U_SWING_MAX = max(1.0, min(12.0, float(parts[1])))
                elif cmd == 'leff':
                    L_EFF = max(0.10, min(1.50, float(parts[1])))
                elif cmd == 'kpsw':
                    KP_SWING_CART = max(0.0, float(parts[1]))
                elif cmd == 'kdsw':
                    KD_SWING_CART = max(0.0, float(parts[1]))
                elif cmd == 'k1': K[0] = float(parts[1])
                elif cmd == 'k2': K[1] = float(parts[1])
                elif cmd == 'k3': K[2] = float(parts[1])
                elif cmd == 'k4': K[3] = float(parts[1])
                elif cmd == 'k5':
                    K[4] = float(parts[1])
                    if K[4] == 0.0:
                        x5_pos_int = 0.0
                elif cmd == 'upos':
                    U_POS_MAX = max(0.5, min(6.0, float(parts[1])))
                elif cmd == 'sp':
                    r_posisi = float(parts[1]) / 100.0
                    x5_pos_int = 0.0
                elif cmd == 'off':
                    sudut_offset = math.radians(float(parts[1]))
                elif cmd == 'db':
                    val = max(0, min(MAX_DUTY, int(float(parts[1]))))
                    DEADBAND_KANAN = val
                    DEADBAND_KIRI = val
                elif cmd == 'dbr':
                    DEADBAND_KANAN = max(0, min(MAX_DUTY, int(float(parts[1]))))
                elif cmd == 'dbl':
                    DEADBAND_KIRI = max(0, min(MAX_DUTY, int(float(parts[1]))))
                elif cmd == 'vb':
                    V_BRAKE_ZERO = max(0.0, min(0.30, float(parts[1]) / 100.0))
                elif cmd == 'p':
                    show_telemetry = not show_telemetry
                    print(f"\n[INFO] Telemetri: {'ON' if show_telemetry else 'OFF'}")
                    return
                elif cmd == 'z':
                    gerakkan_motor(0.0, 0.0)
                    reset_encoder()
                    prev_sudut = -math.pi
                    prev_posisi = 0.0
                    x2_vel = 0.0
                    x4_vel = 0.0
                    x5_pos_int = 0.0
                    r_posisi = 0.0
                    sudut_offset = DEFAULT_OFFSET
                    mode = MODE_IDLE
                    kick_ticks = 0
                    engage_count = 0
                    print("\n>>> [RESET BAWAH] Taruh di 0 cm & biarkan batang gantung diam! <<<")
                    return
                print(
                    f"\n>>> [UPDATE] InvSW={BALIK_ARAH_SWING} | KE={KE_SWING} | USW={U_SWING_MAX}V | "
                    f"KPSW={KP_SWING_CART} | KDSW={KD_SWING_CART} | K={K} <<<"
                )
            except Exception:
                print("\n[ERROR] Perintah: s | x | invsw | ke 8.5 | usw 7.5 | kpsw 12 | kdsw 6.5 | z | p")
        else:
            cmd_buffer += char


# =====================================================================
# 5. KALIBRASI GRAVITASI & LOOP KENDALI HIBRIDA (200 Hz)
# =====================================================================
print("\n==============================================================")
print(" HYBRID CONTROL: PHASE-ALIGNED SWING-UP + ZERO-LOCK BALANCE")
print("  1. Taruh kereta di TENGAH REL (0.0 cm), batang gantung diam.")
print("  2. Setelah [SIAP]:")
print("     - Ketik 's' + Enter -> Mulai SWING-UP otomatis dari bawah.")
print("     - Ketik 'invsw' + Enter -> Balik arah dorongan swing-up.")
print("     - Ketik 'x' + Enter -> Stop darurat / kembali ke IDLE.")
print("==============================================================")
print("Mengkalibrasi titik nol gravitasi dalam 3 detik...")
time.sleep(3)

reset_encoder()
prev_sudut = -math.pi
prev_posisi = 0.0
x2_vel = 0.0
x4_vel = 0.0
x5_pos_int = 0.0
engage_count = 0
arah_rel = -1.0 if BALIK_ARAH_REL else 1.0
print(">>> [SIAP] Ketik 's' untuk mulai Swing-Up, atau angkat batang manual! <<<\n")

last_time = time.ticks_us()
print_counter = 0

try:
    while True:
        now = time.ticks_us()
        if time.ticks_diff(now, last_time) >= DT_US:
            actual_dt = time.ticks_diff(now, last_time) / 1000000.0
            last_time = now

            # 1. BACA ENCODER (0 rad di tegak atas, +-pi di gantung bawah)
            t_pend, t_rail = baca_ticks()
            raw_rad = (t_pend / PPR_PENDULUM) * (2.0 * math.pi)
            x1 = ((raw_rad % (2.0 * math.pi)) - math.pi) - sudut_offset
            x3 = arah_rel * (t_rail / PPR_RAIL) * KELILING_PULLEY

            # 2. HITUNG KECEPATAN TERFILTER (UNWRAP +-PI)
            dx1 = x1 - prev_sudut
            if dx1 > math.pi:
                dx1 -= 2.0 * math.pi
            elif dx1 < -math.pi:
                dx1 += 2.0 * math.pi
            raw_x2 = dx1 / actual_dt
            raw_x4 = (x3 - prev_posisi) / actual_dt
            prev_sudut = x1
            prev_posisi = x3

            alpha = (W_VEL_FILTER * actual_dt) / (1.0 + W_VEL_FILTER * actual_dt)
            x2_vel = x2_vel + alpha * (raw_x2 - x2_vel)
            x4_vel = x4_vel + alpha * (raw_x4 - x4_vel)

            x2 = x2_vel
            x4 = x4_vel

            # 3. HITUNG ENERGI TERNORMALISASI REAL-TIME (-2.0 di bawah -> 0.0 di atas)
            E_norm = (0.5 * (L_EFF / G_GRAV) * (x2 * x2)) + (math.cos(x1) - 1.0)

            # 4. STATE MACHINE: IDLE / SWING_UP / BALANCE
            u = 0.0

            if mode == MODE_IDLE:
                gerakkan_motor(0.0, 0.0)
                if (
                    abs(x1) < SUDUT_ENGAGE
                    and abs(x2) < KEC_SUDUT_ENG
                    and abs(x3 - r_posisi) < POSISI_ENGAGE
                    and abs(x4) < KEC_REL_ENGAGE
                ):
                    engage_count += 1
                    if engage_count >= ENGAGE_TICKS:
                        mode = MODE_BALANCE
                        engage_count = 0
                        x5_pos_int = 0.0
                        print(">>> [MODE: BALANCE] Kendali keseimbangan manual aktif! <<<")
                else:
                    engage_count = 0

            elif mode == MODE_SWINGUP:
                if abs(x3) > POSISI_BATAS:
                    mode = MODE_IDLE
                    kick_ticks = 0
                    gerakkan_motor(0.0, 0.0)
                    print(">>> [OFF - BATAS REL SWING-UP] Kembalikan ke 0 cm, lalu ketik 's'. <<<")

                elif (
                    abs(x1) < SUDUT_CATCH
                    and abs(x2) < KEC_CATCH
                    and abs(x3) < POS_CATCH_MAX
                ):
                    mode = MODE_BALANCE
                    kick_ticks = 0
                    x5_pos_int = 0.0
                    print(f">>> [SWITCH -> BALANCE] Menangkap di {math.degrees(x1):.1f}° (E_n:{E_norm:.2f})! <<<")

                else:
                    u, kick_ticks = hitung_aksi_swingup(x1, x2, x3, x4, E_norm, kick_ticks)
                    gerakkan_motor(u, x4)

            elif mode == MODE_BALANCE:
                if abs(x1) > SUDUT_BATAS or abs(x3) > POSISI_BATAS:
                    alasan = "SUDUT" if abs(x1) > SUDUT_BATAS else "POSISI REL"
                    mode = MODE_IDLE
                    engage_count = 0
                    gerakkan_motor(0.0, 0.0)
                    x5_pos_int = 0.0
                    print(f">>> [OFF - {alasan}] Kembali ke IDLE. Ketik 's' untuk swing-up lagi. <<<")
                else:
                    err_pos = x3 - r_posisi

                    u_pos_raw = (K[2] * err_pos) + (K[3] * x4) + (K[4] * x5_pos_int)
                    u_pos = max(-U_POS_MAX, min(U_POS_MAX, u_pos_raw))

                    if K[4] != 0.0 and abs(x1) < 0.08:
                        if abs(err_pos) > INT_DEADZONE:
                            belum_saturasi = abs(u_pos_raw) < U_POS_MAX
                            mengurangi_sat = (u_pos_raw * (K[4] * err_pos)) < 0
                            if belum_saturasi or mengurangi_sat:
                                x5_pos_int += err_pos * actual_dt
                                x5_pos_int = max(-INT_MAX, min(INT_MAX, x5_pos_int))

                    u_raw = -(
                        (K[0] * x1) +
                        (K[1] * x2) +
                        u_pos
                    )
                    u = max(-U_MAX, min(U_MAX, u_raw))
                    gerakkan_motor(u, x4)

            # 5. TELEMETRI & INPUT SERIAL SETIAP 250 ms
            print_counter += 1
            if print_counter >= 50:
                print_counter = 0
                cek_input_tuning()
                if show_telemetry:
                    if mode == MODE_SWINGUP:
                        print(
                            f"[SWING] Sudut:{math.degrees(x1):6.1f}° | Kec:{x2:5.2f} | "
                            f"E_n:{E_norm:5.2f} | Pos:{x3*100:5.1f}cm | u:{u:6.2f}"
                        )
                    elif mode == MODE_BALANCE:
                        print(
                            f"[BAL]   Sudut:{math.degrees(x1):6.2f}° | Kec:{x2:5.2f} | "
                            f"Pos:{x3*100:5.1f}cm | Vel:{x4*100:5.1f} | Int:{x5_pos_int:5.2f} | u:{u:6.2f}"
                        )

except KeyboardInterrupt:
    pwm_kiri.duty_u16(0)
    pwm_kanan.duty_u16(0)
    print("\nProgram dihentikan. Motor dimatikan.")
