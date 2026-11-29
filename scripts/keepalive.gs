// 每 6 小時向兩個 Supabase 項目各讀一次，減低免費項目因閒置被暫停的機會
// 在 Google Apps Script（script.google.com）執行：貼上本檔 → 選 setup → 執行 → 授權
// 只讀取：主項目回傳各組紀念卡數目；相片項目的列檔請求按權限回傳空清單。兩條金鑰是網站已公開的 publishable key
var TARGETS = [
  { name: '主項目', url: 'https://yilgegtaaxvltjdiguev.supabase.co/rest/v1/rpc/xc_live_cert_cats',
    key: 'sb_publishable_4wBHti1Nh-LJxt6drZsjtQ_t6ICvJ9D', body: { p_event: '48' } },
  { name: '相片項目', url: 'https://nkqwdegcuhldjswbafkg.supabase.co/storage/v1/object/list/xc-photos',
    key: 'sb_publishable_ERC2vNFCfibZmEvpXJSuZA_LpB1XBVT', body: { prefix: '48', limit: 1 } }
];

function keepAlive() {
  var failed = [];
  TARGETS.forEach(function (t) {
    try {
      var res = UrlFetchApp.fetch(t.url, { method: 'post', contentType: 'application/json',
        headers: { apikey: t.key }, payload: JSON.stringify(t.body), muteHttpExceptions: true });
      console.log(t.name + ' HTTP ' + res.getResponseCode());
      if (res.getResponseCode() !== 200) failed.push(t.name + ' HTTP ' + res.getResponseCode());
    } catch (e) {
      failed.push(t.name + ' ' + e.message);
    }
  });
  // 拋出錯誤，Google 才會電郵通知觸發條件執行失敗
  if (failed.length) throw new Error('喚醒失敗：' + failed.join('、'));
}

// 只需執行一次：建立每 6 小時的觸發條件（重複執行不會重複建立），並立即試跑
function setup() {
  ScriptApp.getProjectTriggers().forEach(function (t) {
    if (t.getHandlerFunction() === 'keepAlive') ScriptApp.deleteTrigger(t);
  });
  ScriptApp.newTrigger('keepAlive').timeBased().everyHours(6).create();
  keepAlive();
}
