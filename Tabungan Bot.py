"""
===========================================
  TABUNGAN BERSAMA - TELEGRAM BOT
===========================================
Setup:
1. Buat bot via @BotFather di Telegram → dapatkan TOKEN
2. Buat Google Sheet → aktifkan Google Sheets API
3. Download credentials.json dari Google Cloud Console
4. Install: pip install python-telegram-bot gspread google-auth

Perintah Bot:
  /tambah 50000 gaji bulanan       → catat pemasukan
  /keluar 25000 makan siang        → catat pengeluaran
  /saldo                           → lihat saldo & ringkasan
  /riwayat                         → 10 transaksi terakhir
  /target 1000000 Liburan Bali     → set target tabungan
  /start                           → panduan penggunaan
"""

import logging
import gspread
from google.oauth2.service_account import Credentials
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, ContextTypes, MessageHandler, filters
)
from datetime import datetime
import os

# ─────────────────────────────────────────
#  KONFIGURASI — ganti nilai di sini
# ─────────────────────────────────────────
TELEGRAM_TOKEN   = "ISI_TOKEN_BOT_TELEGRAM_KAMU"
SPREADSHEET_ID   = "ISI_ID_GOOGLE_SHEET_KAMU"       # dari URL sheets
CREDENTIALS_FILE = "credentials.json"               # file dari Google Cloud

# ID Telegram yang boleh pakai bot (isi chat_id kamu & pacar)
# Kosongkan list untuk membiarkan siapa saja pakai: ALLOWED_USERS = []
ALLOWED_USERS = []  # contoh: [123456789, 987654321]

# Nama sheet tab
SHEET_TRANSAKSI = "Transaksi"
SHEET_TARGET    = "Target"

# ─────────────────────────────────────────
#  SETUP GOOGLE SHEETS
# ─────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]

def get_sheet():
    """Koneksi ke Google Sheets."""
    creds = Credentials.from_service_account_file(CREDENTIALS_FILE, scopes=SCOPES)
    client = gspread.authorize(creds)
    spreadsheet = client.open_by_key(SPREADSHEET_ID)
    return spreadsheet

def init_sheets():
    """Buat header sheet jika belum ada."""
    try:
        spreadsheet = get_sheet()

        # Sheet Transaksi
        try:
            ws = spreadsheet.worksheet(SHEET_TRANSAKSI)
        except gspread.WorksheetNotFound:
            ws = spreadsheet.add_worksheet(SHEET_TRANSAKSI, rows=1000, cols=10)

        if ws.row_count == 0 or ws.cell(1, 1).value != "ID":
            ws.clear()
            ws.append_row([
                "ID", "Tanggal", "Waktu", "Jenis",
                "Jumlah", "Kategori", "Catatan", "User", "Username"
            ])

        # Sheet Target
        try:
            wt = spreadsheet.worksheet(SHEET_TARGET)
        except gspread.WorksheetNotFound:
            wt = spreadsheet.add_worksheet(SHEET_TARGET, rows=100, cols=6)

        if wt.row_count == 0 or wt.cell(1, 1).value != "Nama Target":
            wt.clear()
            wt.append_row(["Nama Target", "Jumlah Target", "Tanggal Dibuat", "Status"])

        logger.info("Google Sheets berhasil diinisialisasi.")
    except Exception as e:
        logger.error(f"Gagal init sheets: {e}")

def format_rupiah(angka: float) -> str:
    """Format angka ke format Rupiah."""
    return f"Rp {angka:,.0f}".replace(",", ".")

def is_allowed(user_id: int) -> bool:
    """Cek apakah user diizinkan."""
    if not ALLOWED_USERS:
        return True
    return user_id in ALLOWED_USERS

# ─────────────────────────────────────────
#  HANDLER PERINTAH
# ─────────────────────────────────────────

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Panduan penggunaan."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Maaf, kamu tidak terdaftar.")
        return

    nama = update.effective_user.first_name
    teks = (
        f"💰 *Halo {nama}! Selamat datang di Tabungan Bersama* 💑\n\n"
        "Berikut perintah yang tersedia:\n\n"
        "📥 *Tambah Pemasukan:*\n"
        "`/tambah [jumlah] [catatan]`\n"
        "Contoh: `/tambah 3000000 gaji bulan ini`\n\n"
        "📤 *Catat Pengeluaran:*\n"
        "`/keluar [jumlah] [catatan]`\n"
        "Contoh: `/keluar 50000 makan malam berdua`\n\n"
        "💳 *Cek Saldo:*\n"
        "`/saldo`\n\n"
        "📋 *Riwayat Transaksi:*\n"
        "`/riwayat` atau `/riwayat [jumlah]`\n"
        "Contoh: `/riwayat 20`\n\n"
        "🎯 *Set Target Tabungan:*\n"
        "`/target [jumlah] [nama target]`\n"
        "Contoh: `/target 5000000 Dana Liburan Bali`\n\n"
        "📊 *Dashboard web tersedia di link yang dibagikan admin.*\n\n"
        "_Semangat menabung bersama!_ 💕"
    )
    await update.message.reply_text(teks, parse_mode="Markdown")


async def tambah(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Catat pemasukan."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Kamu tidak terdaftar.")
        return

    args = context.args
    if not args or len(args) < 1:
        await update.message.reply_text(
            "❌ Format salah!\nGunakan: `/tambah [jumlah] [catatan]`\n"
            "Contoh: `/tambah 500000 transfer dari ortu`",
            parse_mode="Markdown"
        )
        return

    try:
        jumlah = float(args[0].replace(".", "").replace(",", ""))
        catatan = " ".join(args[1:]) if len(args) > 1 else "—"
    except ValueError:
        await update.message.reply_text("❌ Jumlah tidak valid. Masukkan angka.")
        return

    now = datetime.now()
    user = update.effective_user
    spreadsheet = get_sheet()
    ws = spreadsheet.worksheet(SHEET_TRANSAKSI)

    # Auto-ID
    semua = ws.get_all_values()
    id_baru = len(semua)  # baris header + data

    ws.append_row([
        id_baru,
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        "PEMASUKAN",
        jumlah,
        "Pemasukan",
        catatan,
        user.full_name,
        f"@{user.username}" if user.username else user.full_name
    ])

    await update.message.reply_text(
        f"✅ *Pemasukan berhasil dicatat!*\n\n"
        f"💰 Jumlah: *{format_rupiah(jumlah)}*\n"
        f"📝 Catatan: {catatan}\n"
        f"🕐 Waktu: {now.strftime('%d/%m/%Y %H:%M')}\n"
        f"👤 Oleh: {user.full_name}",
        parse_mode="Markdown"
    )


async def keluar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Catat pengeluaran."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Kamu tidak terdaftar.")
        return

    args = context.args
    if not args or len(args) < 1:
        await update.message.reply_text(
            "❌ Format salah!\nGunakan: `/keluar [jumlah] [catatan]`\n"
            "Contoh: `/keluar 75000 belanja mingguan`",
            parse_mode="Markdown"
        )
        return

    try:
        jumlah = float(args[0].replace(".", "").replace(",", ""))
        catatan = " ".join(args[1:]) if len(args) > 1 else "—"
    except ValueError:
        await update.message.reply_text("❌ Jumlah tidak valid. Masukkan angka.")
        return

    now = datetime.now()
    user = update.effective_user
    spreadsheet = get_sheet()
    ws = spreadsheet.worksheet(SHEET_TRANSAKSI)

    semua = ws.get_all_values()
    id_baru = len(semua)

    ws.append_row([
        id_baru,
        now.strftime("%Y-%m-%d"),
        now.strftime("%H:%M:%S"),
        "PENGELUARAN",
        jumlah,
        "Pengeluaran",
        catatan,
        user.full_name,
        f"@{user.username}" if user.username else user.full_name
    ])

    await update.message.reply_text(
        f"✅ *Pengeluaran berhasil dicatat!*\n\n"
        f"💸 Jumlah: *{format_rupiah(jumlah)}*\n"
        f"📝 Catatan: {catatan}\n"
        f"🕐 Waktu: {now.strftime('%d/%m/%Y %H:%M')}\n"
        f"👤 Oleh: {user.full_name}",
        parse_mode="Markdown"
    )


async def saldo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan saldo & ringkasan."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Kamu tidak terdaftar.")
        return

    spreadsheet = get_sheet()
    ws = spreadsheet.worksheet(SHEET_TRANSAKSI)
    data = ws.get_all_records()

    if not data:
        await update.message.reply_text("📭 Belum ada transaksi tercatat.")
        return

    bulan_ini = datetime.now().strftime("%Y-%m")
    total_masuk = total_keluar = 0
    bulan_masuk = bulan_keluar = 0

    for row in data:
        try:
            jumlah = float(row.get("Jumlah", 0))
            tgl = str(row.get("Tanggal", ""))
            jenis = str(row.get("Jenis", ""))

            if jenis == "PEMASUKAN":
                total_masuk += jumlah
                if tgl.startswith(bulan_ini):
                    bulan_masuk += jumlah
            elif jenis == "PENGELUARAN":
                total_keluar += jumlah
                if tgl.startswith(bulan_ini):
                    bulan_keluar += jumlah
        except (ValueError, TypeError):
            continue

    saldo_total = total_masuk - total_keluar
    saldo_bulan = bulan_masuk - bulan_keluar

    # Cek target
    try:
        wt = spreadsheet.worksheet(SHEET_TARGET)
        targets = wt.get_all_records()
        target_info = ""
        for t in targets:
            if t.get("Status") == "AKTIF":
                nama_t = t.get("Nama Target", "")
                jumlah_t = float(t.get("Jumlah Target", 0))
                persen = min((saldo_total / jumlah_t) * 100, 100) if jumlah_t > 0 else 0
                bar = "█" * int(persen // 10) + "░" * (10 - int(persen // 10))
                target_info += (
                    f"\n\n🎯 *Target: {nama_t}*\n"
                    f"`{bar}` {persen:.1f}%\n"
                    f"Terkumpul: {format_rupiah(saldo_total)} / {format_rupiah(jumlah_t)}"
                )
    except Exception:
        target_info = ""

    await update.message.reply_text(
        f"💳 *SALDO TABUNGAN BERSAMA*\n"
        f"{'─' * 28}\n"
        f"💰 Total Saldo: *{format_rupiah(saldo_total)}*\n\n"
        f"📅 *Bulan Ini ({datetime.now().strftime('%B %Y')}):*\n"
        f"  📥 Pemasukan : {format_rupiah(bulan_masuk)}\n"
        f"  📤 Pengeluaran: {format_rupiah(bulan_keluar)}\n"
        f"  💵 Selisih   : {format_rupiah(saldo_bulan)}\n\n"
        f"📊 *Keseluruhan:*\n"
        f"  📥 Total Masuk : {format_rupiah(total_masuk)}\n"
        f"  📤 Total Keluar: {format_rupiah(total_keluar)}"
        f"{target_info}",
        parse_mode="Markdown"
    )


async def riwayat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tampilkan riwayat transaksi."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Kamu tidak terdaftar.")
        return

    args = context.args
    jumlah_tampil = 10
    if args:
        try:
            jumlah_tampil = int(args[0])
        except ValueError:
            pass

    spreadsheet = get_sheet()
    ws = spreadsheet.worksheet(SHEET_TRANSAKSI)
    data = ws.get_all_records()

    if not data:
        await update.message.reply_text("📭 Belum ada riwayat transaksi.")
        return

    data_terakhir = data[-jumlah_tampil:][::-1]  # terbaru di atas
    teks = f"📋 *{jumlah_tampil} Transaksi Terakhir*\n{'─' * 28}\n"

    for row in data_terakhir:
        jenis = row.get("Jenis", "")
        ikon = "📥" if jenis == "PEMASUKAN" else "📤"
        jumlah = float(row.get("Jumlah", 0))
        tgl = row.get("Tanggal", "")
        catatan = row.get("Catatan", "—")
        user_nama = row.get("User", "—")

        # Format tanggal
        try:
            dt = datetime.strptime(tgl, "%Y-%m-%d")
            tgl_fmt = dt.strftime("%d/%m")
        except Exception:
            tgl_fmt = tgl

        teks += (
            f"\n{ikon} *{format_rupiah(jumlah)}*\n"
            f"   📝 {catatan}\n"
            f"   👤 {user_nama} · 📅 {tgl_fmt}\n"
        )

    await update.message.reply_text(teks, parse_mode="Markdown")


async def target_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set target tabungan."""
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("⛔ Kamu tidak terdaftar.")
        return

    args = context.args
    if not args or len(args) < 2:
        await update.message.reply_text(
            "❌ Format salah!\nGunakan: `/target [jumlah] [nama target]`\n"
            "Contoh: `/target 5000000 Dana Liburan Bali`",
            parse_mode="Markdown"
        )
        return

    try:
        jumlah = float(args[0].replace(".", "").replace(",", ""))
        nama_target = " ".join(args[1:])
    except ValueError:
        await update.message.reply_text("❌ Jumlah tidak valid.")
        return

    spreadsheet = get_sheet()
    wt = spreadsheet.worksheet(SHEET_TARGET)

    # Nonaktifkan target lama
    semua = wt.get_all_records()
    for i, row in enumerate(semua, start=2):
        if row.get("Status") == "AKTIF":
            wt.update_cell(i, 4, "NONAKTIF")

    # Tambah target baru
    wt.append_row([
        nama_target,
        jumlah,
        datetime.now().strftime("%Y-%m-%d"),
        "AKTIF"
    ])

    await update.message.reply_text(
        f"🎯 *Target tabungan berhasil disimpan!*\n\n"
        f"📌 Nama: *{nama_target}*\n"
        f"💰 Jumlah: *{format_rupiah(jumlah)}*\n\n"
        f"_Semangat menabung bersama!_ 💕",
        parse_mode="Markdown"
    )


async def unknown(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "❓ Perintah tidak dikenali. Ketik /start untuk melihat panduan."
    )

# ─────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────
def main():
    init_sheets()

    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start",  start))
    app.add_handler(CommandHandler("tambah", tambah))
    app.add_handler(CommandHandler("keluar", keluar))
    app.add_handler(CommandHandler("saldo",  saldo))
    app.add_handler(CommandHandler("riwayat", riwayat))
    app.add_handler(CommandHandler("target", target_cmd))
    app.add_handler(MessageHandler(filters.COMMAND, unknown))

    logger.info("Bot Tabungan Bersama berjalan...")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()