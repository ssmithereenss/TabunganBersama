/**
 * ============================================
 *  GOOGLE APPS SCRIPT — API Backend
 *  Tabungan Bersama
 * ============================================
 *
 * CARA PAKAI:
 * 1. Buka Google Sheet kamu
 * 2. Extensions → Apps Script
 * 3. Paste seluruh kode ini
 * 4. Deploy → New Deployment → Web App
 *    - Execute as: Me
 *    - Who has access: Anyone
 * 5. Copy URL deployment → paste ke dashboard HTML
 *
 * Sheet yang dibutuhkan:
 *   - "Transaksi" (dibuat otomatis oleh bot Python)
 *   - "Target"    (dibuat otomatis oleh bot Python)
 */

const SHEET_TRANSAKSI = "Transaksi";
const SHEET_TARGET    = "Target";

function doGet(e) {
  const action = e.parameter.action || "getAll";
  
  try {
    let result;
    if (action === "getAll") {
      result = getAllData();
    } else if (action === "getSaldo") {
      result = getSaldo();
    } else {
      result = { error: "Action tidak dikenali" };
    }

    return ContentService
      .createTextOutput(JSON.stringify(result))
      .setMimeType(ContentService.MimeType.JSON)
      .setHeaders({ "Access-Control-Allow-Origin": "*" });
  } catch (err) {
    return ContentService
      .createTextOutput(JSON.stringify({ error: err.message }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

function getAllData() {
  const ss = SpreadsheetApp.getActiveSpreadsheet();

  // ── Transaksi ──
  let transaksi = [];
  try {
    const ws      = ss.getSheetByName(SHEET_TRANSAKSI);
    const headers = ws.getRange(1, 1, 1, ws.getLastColumn()).getValues()[0];
    const rows    = ws.getRange(2, 1, Math.max(ws.getLastRow() - 1, 1), ws.getLastColumn()).getValues();

    transaksi = rows
      .filter(row => row.some(cell => cell !== ""))
      .map(row => {
        const obj = {};
        headers.forEach((h, i) => { obj[h] = row[i] ?? ""; });
        return obj;
      });
  } catch (e) {
    transaksi = [];
  }

  // ── Target ──
  let target = [];
  try {
    const wt      = ss.getSheetByName(SHEET_TARGET);
    const headers = wt.getRange(1, 1, 1, wt.getLastColumn()).getValues()[0];
    const rows    = wt.getRange(2, 1, Math.max(wt.getLastRow() - 1, 1), wt.getLastColumn()).getValues();

    target = rows
      .filter(row => row.some(cell => cell !== ""))
      .map(row => {
        const obj = {};
        headers.forEach((h, i) => { obj[h] = row[i] ?? ""; });
        return obj;
      });
  } catch (e) {
    target = [];
  }

  return { transaksi, target, timestamp: new Date().toISOString() };
}

function getSaldo() {
  const data  = getAllData();
  let masuk   = 0, keluar = 0;

  data.transaksi.forEach(r => {
    const jml   = parseFloat(r["Jumlah"]) || 0;
    const jenis = String(r["Jenis"] || "").toUpperCase();
    if (jenis === "PEMASUKAN")   masuk  += jml;
    if (jenis === "PENGELUARAN") keluar += jml;
  });

  return {
    saldo:  masuk - keluar,
    masuk,
    keluar,
    count:  data.transaksi.length,
    timestamp: new Date().toISOString()
  };
}