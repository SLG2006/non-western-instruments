// Listening study: saves answers from the website in this spreadsheet.
// Extensions > Apps Script, replace everything with this text, then Deploy > New deployment > Web app,
// Execute as: Me, Who has access: Anyone.
var CODES = {/*CODES*/};
var ANSWERS = ['received', 'set', 'test', 'session', 'seq', 'clip', 'position', 'answer', 'other', 'also_other',
               'ms', 'plays', 'client_time'];
var LISTENERS = ['received', 'set', 'test', 'session', 'seq', 'kind', 'credit', 'name', 'learned_where', 'plays',
                 'years', 'training', 'familiarity', 'device', 'comments', 'lang', 'client_time'];

function doGet() { return reply({ok: true, ready: true}); }

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    if (!e.postData || e.postData.contents.length > 200000) return reply({ok: false, error: 'size'});
    var d = JSON.parse(e.postData.contents);
    var set = Object.prototype.hasOwnProperty.call(CODES, d.key) ? CODES[d.key] : null;
    if (!set || !Array.isArray(d.items) || d.items.length > 200) return reply({ok: false, error: 'link'});
    lock.waitLock(20000);
    var now = new Date().toISOString(), a = [], l = [];
    d.items.forEach(function (i) {
      i.received = now; i.set = set; i.test = d.test ? 'yes' : 'no';
      if (i.kind === 'answer') a.push(row(ANSWERS, i)); else l.push(row(LISTENERS, i));
    });
    save('answers', ANSWERS, a);
    save('listeners', LISTENERS, l);
    return reply({ok: true, saved: a.length + l.length});
  } catch (err) {
    return reply({ok: false, error: String(err)});
  } finally {
    lock.releaseLock();
  }
}

function row(cols, item) { return cols.map(function (c) { return cell(item[c]); }); }

function cell(v) {  // plain text only: nothing a visitor sends can become a formula
  if (typeof v === 'number' && isFinite(v)) return v;
  var s = v === undefined || v === null ? '' : String(v).slice(0, 1000);
  return /^[=+\-@\t\r]/.test(s) ? "'" + s : s;
}

function save(name, cols, rows) {
  if (!rows.length) return;
  var book = SpreadsheetApp.getActiveSpreadsheet();
  var sheet = book.getSheetByName(name);
  if (!sheet) { sheet = book.insertSheet(name); sheet.appendRow(cols); sheet.setFrozenRows(1); }
  sheet.getRange(sheet.getLastRow() + 1, 1, rows.length, cols.length).setValues(rows);
}

function reply(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
