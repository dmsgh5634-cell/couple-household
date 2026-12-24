/* =============================================================================
 * 부부 전용 가계부 — 단일 HTML 앱 (데모 localStorage 모드 + Supabase 실제 DB 연동)
 * -----------------------------------------------------------------------------
 * - 데모 모드: 모든 데이터를 localStorage 에 저장 (Supabase DB에는 아무것도 쓰지 않음)
 * - Supabase 모드: Auth 이메일+비밀번호 로그인 후 ledger_* 테이블을 REST 로 읽고 쓰며,
 *   Realtime(postgres_changes) 실시간 구독 + 탭 복귀/포커스 즉시 동기화 + 30초 백업 폴링,
 *   토큰 자동 갱신, Excel 가져오기/되돌리기까지 실제 DB에 반영한다.
 * - 외부 차트 라이브러리 없이 SVG/CSS 로 차트를 그린다. Excel 입출력은 인라인 SheetJS 사용.
 * ============================================================================= */
(function () {
  'use strict';

  // ===========================================================================
  // 0. 상수 · 유틸
  // ===========================================================================
  var LS_STORE = 'couple-ledger-demo-v1';
  var LS_SESSION = 'couple-ledger-session-v1';
  var LS_SUPA = 'couple-ledger-supabase-config-v1';
  var LS_EXTRA = 'couple-ledger-extra-v1';          // ledger_settings.extra(v1 DB 대체) / tagMeta · tagReports
  var LS_SUMMARY_OPTS = 'couple-ledger-summary-opts-v1';
  var TIMEZONES = ['Asia/Seoul', 'UTC', 'Asia/Tokyo', 'Asia/Shanghai', 'America/Los_Angeles', 'America/New_York', 'Europe/London'];
  var SUB_CURRENCIES = [['', '없음'], ['USD', 'USD — 달러'], ['JPY', 'JPY — 엔'], ['EUR', 'EUR — 유로'], ['CNY', 'CNY — 위안'], ['GBP', 'GBP — 파운드']];

  // 기본 연결값(공개 publishable key — service_role 키가 아니다)
  var DEFAULT_SUPA_URL = 'https://tyhbefdpywddqjhoaxvp.supabase.co';
  var DEFAULT_SUPA_KEY = 'sb_publishable_r0eIAKRqeGNgs0kIL_cRmA_JPadt15_';

  var BOOK_SOEUN = '11111111-1111-4111-8111-111111111101';
  var BOOK_FIXED = '11111111-1111-4111-8111-111111111102';
  var BOOK_EUNHO = '11111111-1111-4111-8111-111111111103';
  var BOOK_SOI   = '11111111-1111-4111-8111-111111111104';
  // 실제 DB 행이 아닌 가상 '통합' 보기 — 4개 가계부(공용·고정·은호·소이) 합산. SQL 마이그레이션 0건.
  var ALL_BOOK_ID = '__all__';
  var ALL_BOOK_NAME = '통합';
  var ALL_BOOK_COLOR = '#334155';
  var LS_UI_BOOK = 'couple-ledger-ui-book-v1';
  // DB 의 ledger_books.name 은 그대로 두고 화면 표시명만 매핑한다(기존 book_id·문자 단축어·Edge Function 안전).
  var BOOK_DISPLAY_NAME = { '소은가게부': '공용', '소은가계부': '공용', '고정지출': '고정', '공용': '공용', '고정': '고정' };

  var PARENT_EMOJI = {
    '수입': '💰', '식비': '🍚', '생활': '🧻', '주거': '🏠', '교통': '🚗', '육아': '🍼',
    '의료·건강': '💊', '문화·여가': '🎬', '의류·미용': '👕', '경조사': '💌', '보험': '🛡️',
    '저축': '🏦', '세금·공과': '🧾', '기타': '📌', '미분류': '📎'
  };
  var PALETTE = ['#0f766e', '#2563eb', '#b45309', '#7c3aed', '#d63c53', '#0891b2', '#db2777', '#65a30d', '#9333ea', '#ea580c', '#475569', '#0d9488', '#be185d', '#4d7c0f'];
  var WEEKDAYS = ['일', '월', '화', '수', '목', '금', '토'];
  var ASSET_TYPE_LABEL = { bank_account: '은행 계좌', cash: '현금', savings: '저축', investment: '투자', card_settlement: '카드 정산', other: '기타' };
  var CARD_TYPE_LABEL = { credit: '신용카드', debit: '체크카드', prepaid: '선불카드', instant: '즉시결제' };
  var ISSUERS = ['신한', '삼성', '현대', 'KB국민', '롯데', 'NH농협', '하나', '우리', '네이버페이', '기타'];
  // DB kind 값 'transfer' 는 그대로 유지하고 화면 표시만 '저축'으로 바꾼다(bright-function·sms-ingest·기존 데이터 호환).
  var KIND_LABEL = { expense: '지출', income: '수입', transfer: '저축' };
  var SAVINGS_PARENT = '저축';
  var SAVINGS_QUICK_ORDER = ['상조', '청약', '적금'];
  // 저축 대분류('저축') 소분류나 kind='transfer' 분류는 저축(상조·청약·적금) 전용 분류로 다룬다.
  // 기존 DB 에 '저축/적금' 이 kind='expense' 로 남아 있어도 화면에서는 저축 분류로 매핑한다.
  function isSavingsCategory(c) { return !!c && (c.kind === 'transfer' || c.parent === SAVINGS_PARENT); }
  function catEffectiveKind(c) { if (!c) return ''; return isSavingsCategory(c) ? 'transfer' : (c.kind || 'expense'); }
  function catMatchesKind(c, kind) {
    if (!c) return false;
    var k = catEffectiveKind(c);
    return k === kind || (k === 'both') || (k === 'expense' && kind === 'both');
  }
  function savingsCategories() {
    var list = (store && store.categories ? store.categories : []).filter(function (c) { return c && c.active !== false && isSavingsCategory(c); });
    return list.sort(function (a, b) {
      var ai = SAVINGS_QUICK_ORDER.indexOf(a.name), bi = SAVINGS_QUICK_ORDER.indexOf(b.name);
      if (ai >= 0 || bi >= 0) return (ai < 0 ? 99 : ai) - (bi < 0 ? 99 : bi);
      return categorySortCmp(a, b);
    });
  }
  function savingsQuickChipsHtml(selectedId) {
    var list = savingsCategories();
    if (!list.length) return '';
    return list.map(function (c) {
      return '<button type="button" class="chip tx-cat-quick-btn' + (c.id === selectedId ? ' active' : '') + '" data-action="cat-quick" data-id="' + esc(c.id) + '">' + esc(c.name) + '</button>';
    }).join('');
  }
  var SETTLE_LABEL = { none: '해당 없음', unsettled: '미정산', settled: '정산 완료' };
  var SOURCE_LABEL = { manual: '수동', sms: '문자', excel_import: '엑셀', recurring: '고정' };

  function byId(id) { return document.getElementById(id); }
  // RFC4122 v4 UUID (Supabase uuid PK 용). crypto.randomUUID 가 없는 환경도 지원.
  function uuidv4() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    } catch (e) { /* fall through */ }
    var bytes = new Array(16);
    var c = window.crypto || window.msCrypto;
    if (c && c.getRandomValues) { var arr = new Uint8Array(16); c.getRandomValues(arr); for (var j = 0; j < 16; j++) bytes[j] = arr[j]; }
    else { for (var k = 0; k < 16; k++) bytes[k] = Math.floor(Math.random() * 256); }
    bytes[6] = (bytes[6] & 0x0f) | 0x40;
    bytes[8] = (bytes[8] & 0x3f) | 0x80;
    var hex = bytes.map(function (b) { return (b + 0x100).toString(16).slice(1); }).join('');
    return hex.slice(0, 8) + '-' + hex.slice(8, 12) + '-' + hex.slice(12, 16) + '-' + hex.slice(16, 20) + '-' + hex.slice(20);
  }
  function uid() { return uuidv4(); }
  function esc(v) {
    return String(v == null ? '' : v).replace(/[&<>"']/g, function (c) {
      return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c];
    });
  }
  function pad2(n) { return n < 10 ? '0' + n : String(n); }
  function round1(v) { return Math.round(v * 10) / 10; }
  function trimZero(s) { return String(s).replace(/\.0$/, ''); }

  function ymd(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1) + '-' + pad2(d.getDate()); }
  function parseYMD(s) { var p = String(s).split('-').map(Number); return new Date(p[0], p[1] - 1, p[2]); }
  function addDays(d, n) { var x = new Date(d.getTime()); x.setDate(x.getDate() + n); return x; }
  function todayYMD() { return ymd(new Date()); }
  function monthKeyOf(d) { return d.getFullYear() + '-' + pad2(d.getMonth() + 1); }
  function monthLabel(mk) { var p = String(mk).split('-'); return p[0] + '년 ' + Number(p[1]) + '월'; }
  function addMonths(mk, delta) { var p = String(mk).split('-').map(Number); return monthKeyOf(new Date(p[0], p[1] - 1 + delta, 1)); }
  function daysInMonth(mk) { var p = String(mk).split('-').map(Number); return new Date(p[0], p[1], 0).getDate(); }
  function weekdayLabel(dateStr) { return WEEKDAYS[parseYMD(dateStr).getDay()]; }
  function dateLabelKo(dateStr) { var d = parseYMD(dateStr); return (d.getMonth() + 1) + '월 ' + d.getDate() + '일 (' + WEEKDAYS[d.getDay()] + ')'; }

  function fmtNum(n) { return Math.round(Number(n) || 0).toLocaleString('ko-KR'); }
  function fmtWon(n) { var v = Math.round(Number(n) || 0); return (v < 0 ? '-' : '') + Math.abs(v).toLocaleString('ko-KR') + '원'; }
  function fmtShort(n) {
    var a = Math.abs(Number(n) || 0);
    var sign = n < 0 ? '-' : '';
    if (a >= 100000000) return sign + trimZero((a / 100000000).toFixed(1)) + '억';
    if (a >= 10000) return sign + trimZero((a / 10000).toFixed(1)) + '만';
    if (a >= 1000) return sign + trimZero((a / 1000).toFixed(1)) + '천';
    return sign + fmtNum(a);
  }
  function splitTags(s) {
    var out = [];
    String(s || '').split(/[,\s#]+/).forEach(function (x) {
      var t = x.trim();
      if (t && out.indexOf(t) < 0) out.push(t);
    });
    return out;
  }
  function normKey(s) {
    return String(s == null ? '' : s).trim().toLowerCase().replace(/\s+/g, '').replace(/[·・,\-_/()\[\]]/g, '');
  }
  function mulberry32(seed) {
    return function () {
      seed |= 0; seed = (seed + 0x6D2B79F5) | 0;
      var t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function deepCopy(o) { return JSON.parse(JSON.stringify(o)); }
  function isMobileLayout() { return window.innerWidth < 1024; }

  // ---- 모바일 홈/탭 개편용 상수 · 헬퍼 ----
  var HOME_TAB_VIEWS = ['calendar', 'daily', 'assets', 'cards', 'budgets'];
  var HOME_ACTIVE_VIEWS = ['calendar', 'daily', 'assets', 'cards', 'budgets', 'search'];
  function isHomeGroupView() { return HOME_TAB_VIEWS.indexOf(ui && ui.view) >= 0; }
  function shortMonthLabel(mk) { var p = String(mk).split('-'); return String(p[0]).slice(-2) + '년 ' + Number(p[1]) + '월'; }
  function rangeLabel(range) {
    function md(ds) { var p = String(ds).split('-'); return Number(p[1]) + '월 ' + Number(p[2]) + '일'; }
    return md(range.from) + ' - ' + md(range.to);
  }
  var TAG_PALETTE = ['#0f766e', '#2563eb', '#b45309', '#7c3aed', '#d63c53', '#0891b2', '#db2777', '#65a30d', '#9333ea', '#ea580c'];
  function tagColor(tag) {
    var meta = tagMeta()[String(tag || '')];
    if (meta && meta.color) return meta.color;
    var s = String(tag || ''), h = 0;
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return TAG_PALETTE[h % TAG_PALETTE.length];
  }
  var MEMBER_NAME_KO = { '소이': '이소이', '은호': '이은호' };
  function memberDisplayName(n) { var s = String(n == null ? '' : n).trim(); return s ? (MEMBER_NAME_KO[s] || s) : ''; }
  function memberShortName(n) {
    var s = String(n == null ? '' : n).trim();
    if (!s) return '';
    if (s === '이소이' || s === '소이') return '소이';
    if (s === '이은호' || s === '은호') return '은호';
    return s;
  }
  function memberNameByUserId(uid) {
    if (!uid || !store || !store.members) return '';
    var m = store.members.filter(function (x) { return x.userId === uid; })[0];
    return m && m.displayName ? memberDisplayName(m.displayName) : '';
  }
  // 거래의 담당 사용자(누구 돈/카드인지) 판정 — 통계 사용자별 비중 · 검색 등록자 필터 · 목록 등록자 표시에 공용 사용
  function ownerOfTxn(t) {
    if (!t) return '공용';
    if (t.registrant) {
      var r = memberShortName(t.registrant);
      if (r === '소이' || r === '은호') return r;
    }
    if (t.createdBy) {
      var by = memberShortName(memberNameByUserId(t.createdBy));
      if (by === '소이' || by === '은호') return by;
    }
    var card = t.cardId ? cardById(t.cardId) : null;
    if (card && card.name) { if (/소이/.test(card.name)) return '소이'; if (/은호/.test(card.name)) return '은호'; }
    var a = t.assetId ? assetById(t.assetId) : null;
    if (a && a.name) { if (/소이/.test(a.name)) return '소이'; if (/은호/.test(a.name)) return '은호'; }
    if (t.kind === 'transfer' && t.toAssetId) {
      var ta = assetById(t.toAssetId);
      if (ta && ta.name) { if (/소이/.test(ta.name)) return '소이'; if (/은호/.test(ta.name)) return '은호'; }
    }
    if (t.bookId === BOOK_SOI) return '소이';
    if (t.bookId === BOOK_EUNHO) return '은호';
    return '공용';
  }
  function registrantOf(t) {
    var o = ownerOfTxn(t);
    if (o === '공용') return '공용';
    return memberDisplayName(o);
  }

  // ---- 설정 extra JSON (ledger_settings.extra · localStorage fallback) ----
  function defaultSettings() {
    return { householdName: '우리 가계부', monthStartDay: 1, weekStartDow: 0, currency: 'KRW', subCurrency: '', timezone: 'Asia/Seoul', extra: {} };
  }
  function settingsExtra() {
    if (!store) return {};
    if (!store.settings) store.settings = defaultSettings();
    if (!store.settings.extra || typeof store.settings.extra !== 'object' || Array.isArray(store.settings.extra)) store.settings.extra = {};
    return store.settings.extra;
  }
  function loadExtraFallback() {
    try { return JSON.parse(localStorage.getItem(LS_EXTRA) || 'null'); } catch (e) { return null; }
  }
  function saveExtraFallback(ex) {
    try { localStorage.setItem(LS_EXTRA, JSON.stringify(ex || {})); } catch (e) { /* ignore */ }
  }
  function saveSettingsExtra() {
    if (store && store.settings) saveExtraFallback(settingsExtra());
  }
  // ---- 복지카드 연간 한도·잔액 차감 (ledger_settings.extra.welfareCards · SQL 변경 없음) ----
  // 카드별 { enabled, annualLimit, resetMonth, baselineDate, baselineYear, baselineUsed } 를 카드 ID 키로 저장한다.
  // 이름이 '은호행복'인 카드는 설정이 아직 없어도 기본값(2026-11-20 기준 3,490,125원 사용 / 잔여 9,875원)으로 바로 보여 주고,
  // 사용자가 수정·저장·해제하면 그 값이 welfareCards 에 저장된다.
  var WELFARE_DEFAULT_CARD_NAME = '은호행복';
  function welfareDefaults() {
    return { enabled: true, annualLimit: 3500000, resetMonth: 1, baselineYear: 2026, baselineDate: '2026-11-20', baselineUsed: 3490125 };
  }
  function isWelfareDefaultCard(card) {
    if (!card) return false;
    var nk = normKey(card.name || '');
    var want = normKey(WELFARE_DEFAULT_CARD_NAME);
    return nk === want || nk.indexOf(want) >= 0;
  }
  function welfareCardsMap() {
    var ex = settingsExtra();
    if (!ex.welfareCards || typeof ex.welfareCards !== 'object' || Array.isArray(ex.welfareCards)) ex.welfareCards = {};
    return ex.welfareCards;
  }
  function normalizeWelfareConfig(cfg) {
    var d = welfareDefaults();
    cfg = cfg || {};
    var lim = Math.max(0, Math.round(Number(cfg.annualLimit != null ? cfg.annualLimit : d.annualLimit) || 0));
    var rm = Math.min(12, Math.max(1, Math.round(Number(cfg.resetMonth) || d.resetMonth)));
    var bd = String(cfg.baselineDate || '').trim().slice(0, 10);
    if (!/^\d{4}-\d{2}-\d{2}$/.test(bd)) bd = '';
    var bu = Math.max(0, Math.round(Number(cfg.baselineUsed) || 0));
    return {
      enabled: cfg.enabled !== false,
      annualLimit: lim,
      resetMonth: rm,
      baselineDate: bd || null,
      baselineYear: bd ? Number(bd.slice(0, 4)) : null,
      baselineUsed: bd ? bu : 0
    };
  }
  function welfareConfigFor(card) {
    if (!card) return null;
    var mapW = welfareCardsMap();
    if (mapW[card.id] && typeof mapW[card.id] === 'object') return normalizeWelfareConfig(mapW[card.id]);
    if (isWelfareDefaultCard(card)) return normalizeWelfareConfig(welfareDefaults());
    return null;
  }
  function welfareState(card, cfg, todayDate) {
    cfg = cfg ? normalizeWelfareConfig(cfg) : normalizeWelfareConfig(welfareConfigFor(card));
    var now = todayDate || new Date();
    var y = now.getFullYear();
    if (now < new Date(y, cfg.resetMonth - 1, 1)) y -= 1;
    var cycleStart = y + '-' + pad2(cfg.resetMonth) + '-01';
    var cycleEndExclusive = (y + 1) + '-' + pad2(cfg.resetMonth) + '-01';
    // 기준 연도(baselineYear)일 때만 기준일 기사용액을 더하고, 다음 해에는 0 에서 시작해 그 해 거래만 차감한다.
    var baselineApplied = !!(cfg.baselineDate && cfg.baselineYear === y);
    var extraUsed = 0;
    (store && store.transactions ? store.transactions : []).forEach(function (t) {
      if (!t || t.kind !== 'expense' || t.cardId !== card.id || !t.date) return;
      if (t.date < cycleStart || t.date >= cycleEndExclusive) return;
      if (baselineApplied && !(t.date > cfg.baselineDate)) return; // 기준일 당일까지는 기사용액에 포함
      extraUsed += Number(t.amount) || 0;
    });
    var used = (baselineApplied ? cfg.baselineUsed : 0) + extraUsed;
    var limit = cfg.annualLimit;
    var remaining = Math.max(0, limit - used);
    var over = Math.max(0, used - limit);
    var rawPct = limit > 0 ? (used / limit * 100) : 0;
    return {
      config: cfg, cycleYear: y, cycleStart: cycleStart, limit: limit, used: used, extraUsed: extraUsed,
      baselineApplied: baselineApplied, remaining: remaining, over: over, rawPct: rawPct, usedPct: Math.min(100, rawPct)
    };
  }
  function welfarePctText(v) { return (Math.round(v * 10) / 10).toFixed(1); }
  function moveCardOrder(cardId, dir) {
    if (!cardId || !dir) return false;
    var idx = -1;
    for (var i = 0; i < store.cards.length; i++) { if (store.cards[i].id === cardId) { idx = i; break; } }
    var j = idx + dir;
    if (idx < 0 || j < 0 || j >= store.cards.length) return false;
    var tmp = store.cards[idx]; store.cards[idx] = store.cards[j]; store.cards[j] = tmp;
    store.cards.forEach(function (c, k) { c.sortOrder = k + 1; });
    persist();
    return true;
  }
  // ---- 문자 키워드 → 가계부 자동 이동(라우팅) 규칙 (ledger_settings.extra.smsRoutes · DB 스키마 변경 없음) ----
  function smsRoutes() {
    var ex = settingsExtra();
    if (!Array.isArray(ex.smsRoutes)) ex.smsRoutes = [];
    return ex.smsRoutes;
  }
  function smsRoutePriorityOf(r) {
    var n = r && r.priority != null ? Number(r.priority) : NaN;
    return isFinite(n) ? n : 100;
  }
  function smsRouteBookIdOf(r) { return r ? (r.bookId || r.book_id || '') : ''; }
  function smsRouteKeywordOf(r) { return r ? String(r.keyword || '').trim() : ''; }
  function sortedSmsRoutes() {
    return smsRoutes().map(function (r, i) { return { r: r, i: i }; }).sort(function (a, b) {
      return smsRoutePriorityOf(a.r) - smsRoutePriorityOf(b.r) || (a.i - b.i);
    }).map(function (x) { return x.r; });
  }
  function normalizeSmsRoutesOrder() {
    var arr = sortedSmsRoutes();
    arr.forEach(function (r, i) { r.priority = (i + 1) * 10; });
    settingsExtra().smsRoutes = arr;
    return arr;
  }
  function smsRouteBookName(rule) {
    if (!rule) return '';
    var bid = smsRouteBookIdOf(rule);
    if (bid && store && store.books) {
      var b = store.books.filter(function (x) { return x.id === bid; })[0];
      if (b) return displayBookName(b);
    }
    return displayBookName(String(rule.bookName || rule.book_name || '').trim()) || '가계부';
  }
  // ---- 문자 키워드 → 분류(카테고리) 자동 지정 규칙 (ledger_settings.extra.smsCategoryRules · DB 스키마 변경 없음) ----
  function smsCategoryRules() {
    var ex = settingsExtra();
    if (!Array.isArray(ex.smsCategoryRules)) ex.smsCategoryRules = [];
    return ex.smsCategoryRules;
  }
  function smsCategoryPriorityOf(r) {
    var n = r && r.priority != null ? Number(r.priority) : NaN;
    return isFinite(n) ? n : 100;
  }
  function smsCategoryIdOf(r) { return r ? (r.categoryId || r.category_id || '') : ''; }
  function smsCategoryKeywordOf(r) { return r ? String(r.keyword || '').trim() : ''; }
  function sortedSmsCategoryRules() {
    return smsCategoryRules().map(function (r, i) { return { r: r, i: i }; }).sort(function (a, b) {
      return smsCategoryPriorityOf(a.r) - smsCategoryPriorityOf(b.r) || (a.i - b.i);
    }).map(function (x) { return x.r; });
  }
  function normalizeSmsCategoryRulesOrder() {
    var arr = sortedSmsCategoryRules();
    arr.forEach(function (r, i) { r.priority = (i + 1) * 10; });
    settingsExtra().smsCategoryRules = arr;
    return arr;
  }
  function smsCategoryLabel(rule) {
    if (!rule) return '';
    var cid = smsCategoryIdOf(rule);
    if (cid && store && store.categories) {
      var c = store.categories.filter(function (x) { return x.id === cid; })[0];
      if (c) return c.parent + ' · ' + c.name;
    }
    return String(rule.categoryName || rule.category_name || '').trim() || '분류';
  }
  // ---- 문자 자동화 통합 규칙: 제목 치환(ledger_sms_rules) + 가계부 이동(extra.smsRoutes) + 분류(extra.smsCategoryRules) 를 키워드로 묶는다 ----
  //   다중 키워드(쉼표 구분)는 키워드별 개별 행으로 펼쳐 저장해 기존 bright-function 파서(재배포 없이)가 각각 매칭하게 하고,
  //   UI 에서는 extra.smsRuleGroups 연결표로 그 행들을 한 카드("의원, 병원")로 묶는다.
  function smsNormKeyword(s) { return String(s == null ? '' : s).trim().toLowerCase().replace(/\s+/g, ''); }
  function smsReplaceRules() {
    return (store && store.smsRules ? store.smsRules : []).filter(function (r) { return r && r.ruleType === 'replace'; });
  }
  function smsRuleGroupsMeta() {
    var ex = settingsExtra();
    if (!Array.isArray(ex.smsRuleGroups)) ex.smsRuleGroups = [];
    return ex.smsRuleGroups;
  }
  // "의원, 병원" / 전각 쉼표(，) · 모점(、) → ['의원', '병원'] (앞뒤 공백·빈 항목·중복 제거)
  function smsParseKeywords(input) {
    var raw = String(input == null ? '' : input);
    var parts = raw.split(/[,，、]/);
    var out = [], seen = {};
    parts.forEach(function (p) {
      var s = p.replace(/\s+/g, ' ').trim();
      if (!s) return;
      var n = smsNormKeyword(s);
      if (!n || seen[n]) return;
      seen[n] = true;
      out.push(s);
    });
    return out;
  }
  function smsResolveBookId(rule) {
    if (!rule) return '';
    var bid = smsRouteBookIdOf(rule);
    if (bid && store && store.books && store.books.some(function (b) { return b.id === bid; })) return bid;
    var bn = String(rule.bookName || rule.book_name || '').trim();
    if (bn && store && store.books) {
      var hit = store.books.filter(function (b) { return b.name === bn || displayBookName(b) === bn || normKey(displayBookName(b)) === normKey(bn); })[0];
      if (hit) return hit.id;
    }
    return '';
  }
  function smsResolveCategoryId(rule) {
    if (!rule) return '';
    var cid = smsCategoryIdOf(rule);
    if (cid && store && store.categories && store.categories.some(function (c) { return c.id === cid; })) return cid;
    var cn = String(rule.categoryName || rule.category_name || '').trim();
    if (cn && store && store.categories) {
      var hit = store.categories.filter(function (c) { return (c.parent + ' · ' + c.name) === cn || (c.parent + ' > ' + c.name) === cn || c.name === cn; })[0];
      if (hit) return hit.id;
    }
    return '';
  }
  // 가계부 이동·분류 규칙이 실제 bright-function 파이프라인에서 매칭될 키워드.
  //  - 치환 대상이 merchant: 파싱 후 가맹점만 바뀌고 치환된 원문(transformed_text)에는 원래 키워드가 남아 있어 그대로 매칭된다.
  //  - 치환 대상이 raw: 파싱 전 원문이 치환되므로, 치환 결과에 원래 키워드가 남으면 원래 키워드를, 아니면 치환 결과를 키워드로 쓴다.
  function smsEffectiveMatchKeyword(keyword, replacement, targetField) {
    var k = String(keyword == null ? '' : keyword).trim();
    var rep = String(replacement == null ? '' : replacement).trim();
    if (!rep) return k;
    if ((targetField || 'raw') === 'merchant') return k;
    var nk = smsNormKeyword(k), nr = smsNormKeyword(rep);
    if (nk && nr.indexOf(nk) >= 0) return k;
    return rep || k;
  }
  // 통합 규칙 객체(단일 키워드·다중 키워드 공통) 생성 — replaceRules/routeRules/catRules 배열이 실제 저장 행들이다.
  function smsUnifiedGroupFromRows(groupId, keywords, repRules, routeRules, catRules, order) {
    var kws = (keywords || []).map(function (k) { return String(k == null ? '' : k).trim(); }).filter(Boolean);
    var rs = (repRules || []).filter(Boolean), ts = (routeRules || []).filter(Boolean), cs = (catRules || []).filter(Boolean);
    var rep0 = rs[0] || null, rt0 = ts[0] || null, ct0 = cs[0] || null;
    var g = {
      groupId: groupId || null,
      keywords: kws,
      keyword: kws.join(', '),
      replaceRules: rs, routeRules: ts, catRules: cs,
      replaceRule: rep0, route: rt0, catRule: ct0,
      replace: rep0 ? String(rep0.replacement || '').trim() : '',
      targetField: rep0 ? (rep0.targetField || 'raw') : 'merchant',
      order: order
    };
    g.bookId = smsResolveBookId(rt0);
    g.categoryId = smsResolveCategoryId(ct0);
    var all = rs.concat(ts, cs);
    g.active = all.length ? all.every(function (p) { return p.active !== false && p.is_active !== false; }) : true;
    var minP = 100;
    all.forEach(function (p) { var n = Number(p.priority); if (isFinite(n) && n > 0 && n < minP) minP = n; });
    g.primaryPriority = minP;
    g.uid = groupId ? ('g:' + String(groupId)) : rep0 ? ('r:' + String(rep0.id || '')) : rt0 ? ('t:' + String(rt0.id || '')) : ('c:' + String(ct0 ? ct0.id || '' : ''));
    return g;
  }
  // 통합 규칙에 속한 모든 저장 행(치환·이동·분류)
  function smsUnifiedGroupRows(g) {
    if (!g) return [];
    var out = [];
    var add = function (arr) { (arr || []).forEach(function (x) { if (x && out.indexOf(x) < 0) out.push(x); }); };
    add(g.replaceRules && g.replaceRules.length ? g.replaceRules : (g.replaceRule ? [g.replaceRule] : []));
    add(g.routeRules && g.routeRules.length ? g.routeRules : (g.route ? [g.route] : []));
    add(g.catRules && g.catRules.length ? g.catRules : (g.catRule ? [g.catRule] : []));
    return out;
  }
  function smsUnifiedGroups() {
    var reps = smsReplaceRules().map(function (r, i) { return { r: r, i: i }; })
      .sort(function (a, b) { return (Number(a.r.priority) || 100) - (Number(b.r.priority) || 100) || (a.i - b.i); })
      .map(function (x) { return x.r; });
    var routes = sortedSmsRoutes();
    var cats = sortedSmsCategoryRules();
    var usedRep = {}, usedRoute = {}, usedCat = {};
    var repById = {}, routeById = {}, catRuleById = {};
    reps.forEach(function (r) { if (r && r.id != null && r.id !== '') repById[String(r.id)] = r; });
    routes.forEach(function (r) { if (r && r.id != null && r.id !== '') routeById[String(r.id)] = r; });
    cats.forEach(function (r) { if (r && r.id != null && r.id !== '') catRuleById[String(r.id)] = r; });
    var groups = [];
    var seq = 0;
    // 1) 명시적 다중 키워드 그룹 — extra.smsRuleGroups 의 id 목록으로 키워드별 행을 한 카드로 묶는다.
    smsRuleGroupsMeta().forEach(function (mg) {
      if (!mg || typeof mg !== 'object' || !mg.id) return;
      var rs = (Array.isArray(mg.replaceIds) ? mg.replaceIds : []).map(function (id) { return repById[String(id)]; })
        .filter(function (r) { return r && !usedRep[String(r.id)]; });
      var ts = (Array.isArray(mg.routeIds) ? mg.routeIds : []).map(function (id) { return routeById[String(id)]; })
        .filter(function (r) { return r && !usedRoute[String(r.id)]; });
      var cs = (Array.isArray(mg.catIds) ? mg.catIds : []).map(function (id) { return catRuleById[String(id)]; })
        .filter(function (r) { return r && !usedCat[String(r.id)]; });
      if (!rs.length && !ts.length && !cs.length) return;
      rs.forEach(function (r) { usedRep[String(r.id)] = true; });
      ts.forEach(function (r) { usedRoute[String(r.id)] = true; });
      cs.forEach(function (r) { usedCat[String(r.id)] = true; });
      var kws = (Array.isArray(mg.keywords) ? mg.keywords : []).map(function (k) { return String(k == null ? '' : k).trim(); }).filter(Boolean);
      if (!kws.length) {
        var srcRow = rs.length ? rs : ts.length ? ts : cs;
        srcRow.forEach(function (r) {
          var k = rs.length ? String(r.pattern || '').trim() : String(r.keyword || '').trim();
          if (k) kws.push(k);
        });
      }
      groups.push(smsUnifiedGroupFromRows(String(mg.id), kws, rs, ts, cs, seq++));
    });
    // 2) 나머지 단일 키워드 행 — 키워드가 같은 치환·이동·분류를 기존 방식대로 병합(100% 역호환)
    var routeKey = function (x, i) { return x && x.id != null && x.id !== '' ? String(x.id) : ('__r' + i); };
    var catKey = function (x, i) { return x && x.id != null && x.id !== '' ? String(x.id) : ('__c' + i); };
    var takeRoute = function (matchFn) {
      for (var i = 0; i < routes.length; i++) {
        var k = routeKey(routes[i], i);
        if (usedRoute[k]) continue;
        if (matchFn(routes[i])) { usedRoute[k] = true; return routes[i]; }
      }
      return null;
    };
    var takeCat = function (matchFn) {
      for (var i = 0; i < cats.length; i++) {
        var k = catKey(cats[i], i);
        if (usedCat[k]) continue;
        if (matchFn(cats[i])) { usedCat[k] = true; return cats[i]; }
      }
      return null;
    };
    reps.forEach(function (r) {
      if (r && r.id != null && r.id !== '' && usedRep[String(r.id)]) return;
      var pattern = String(r.pattern || '').trim();
      var repl = String(r.replacement || '').trim();
      var tf = r.targetField || 'raw';
      var nk = smsNormKeyword(pattern), nr = smsNormKeyword(repl);
      var route = takeRoute(function (x) { return !!nk && smsNormKeyword(smsRouteKeywordOf(x)) === nk; });
      if (!route && tf !== 'merchant' && repl) route = takeRoute(function (x) { return !!nr && smsNormKeyword(smsRouteKeywordOf(x)) === nr; });
      var cat = takeCat(function (x) { return !!nk && smsNormKeyword(smsCategoryKeywordOf(x)) === nk; });
      if (!cat && tf !== 'merchant' && repl) cat = takeCat(function (x) { return !!nr && smsNormKeyword(smsCategoryKeywordOf(x)) === nr; });
      groups.push(smsUnifiedGroupFromRows(null, [pattern], [r], route ? [route] : [], cat ? [cat] : [], seq++));
    });
    routes.forEach(function (x, i) {
      var k = routeKey(x, i);
      if (usedRoute[k]) return;
      usedRoute[k] = true;
      var nk = smsNormKeyword(smsRouteKeywordOf(x));
      var cat = takeCat(function (c) { return !!nk && smsNormKeyword(smsCategoryKeywordOf(c)) === nk; });
      groups.push(smsUnifiedGroupFromRows(null, [smsRouteKeywordOf(x)], [], [x], cat ? [cat] : [], seq++));
    });
    cats.forEach(function (x, i) {
      var k = catKey(x, i);
      if (usedCat[k]) return;
      usedCat[k] = true;
      groups.push(smsUnifiedGroupFromRows(null, [smsCategoryKeywordOf(x)], [], [], [x], seq++));
    });
    groups.sort(function (a, b) { return (a.primaryPriority - b.primaryPriority) || (a.order - b.order); });
    return groups;
  }
  // 통합 규칙 순서대로 각 규칙(다중 키워드는 펼쳐진 모든 행)의 priority 를 (i+1)*10 으로 맞추고,
  // extra 배열 순서와 다중 키워드 그룹 연결표(extra.smsRuleGroups)를 다시 쓴다.
  function smsApplyUnifiedOrder(groups) {
    var ex = settingsExtra();
    var routeOut = [], catOut = [], metaOut = [];
    (groups || []).forEach(function (g, i) {
      var p = (i + 1) * 10;
      var rs = g.replaceRules && g.replaceRules.length ? g.replaceRules : (g.replaceRule ? [g.replaceRule] : []);
      var ts = g.routeRules && g.routeRules.length ? g.routeRules : (g.route ? [g.route] : []);
      var cs = g.catRules && g.catRules.length ? g.catRules : (g.catRule ? [g.catRule] : []);
      rs.forEach(function (r) { r.priority = p; });
      ts.forEach(function (r) { r.priority = p; routeOut.push(r); });
      cs.forEach(function (r) { r.priority = p; catOut.push(r); });
      if (g.groupId && g.keywords && g.keywords.length > 1) {
        metaOut.push({
          id: String(g.groupId), keywords: g.keywords.slice(),
          replaceIds: rs.map(function (r) { return String(r.id); }),
          routeIds: ts.map(function (r) { return String(r.id); }),
          catIds: cs.map(function (r) { return String(r.id); })
        });
      }
    });
    ex.smsRoutes = routeOut;
    ex.smsCategoryRules = catOut;
    ex.smsRuleGroups = metaOut;
  }
  function smsUnifiedCategoryText(g) {
    if (!g || !g.categoryId) return '';
    var c = catById(g.categoryId);
    return c ? (c.parent + ' > ' + c.name) : '';
  }
  var SMS_TARGET_LABEL = { raw: '원문', merchant: '가맹점/제목', memo: '메모' };
  function tagMeta() {
    var ex = settingsExtra();
    if (!ex.tagMeta || typeof ex.tagMeta !== 'object' || Array.isArray(ex.tagMeta)) ex.tagMeta = {};
    return ex.tagMeta;
  }
  function tagMetaOf(tag) {
    var m = tagMeta()[String(tag || '')];
    if (!m) { m = {}; tagMeta()[String(tag || '')] = m; }
    return m;
  }
  function defaultTagReports() {
    return {
      groups: [{
        id: 'tg_default', name: '기본 태그 리포트', order: 1,
        reports: [
          { id: 'tr_items', name: '항목', metric: 'tag_total', tags: [], period: 'month' },
          { id: 'tr_trend', name: '추이', metric: 'tag_trend', tags: [], period: 'month' },
          { id: 'tr_card', name: '카드별', metric: 'tag_card', tags: [], period: 'month' },
          { id: 'tr_category', name: '분류별', metric: 'category', tags: [], period: 'month' }
        ]
      }]
    };
  }
  var TAG_METRIC_LABEL = { tag_total: '항목', tag_trend: '추이', tag_card: '카드별', category: '분류별', tag_category: '분류별', category_trend: '분류별 추이' };
  var TAG_LABEL_METRIC = { '항목': 'tag_total', '추이': 'tag_trend', '카드별': 'tag_card', '분류별': 'category', '분류별 추이': 'category_trend' };
  var TAG_PERIOD_LABEL = { month: '이번 달', '3m': '최근 3개월', '6m': '최근 6개월', '12m': '최근 12개월', all: '전체' };
  var TAG_PERIOD_OPTIONS = [['month', '이번 달'], ['3m', '최근 3개월'], ['6m', '최근 6개월'], ['12m', '최근 12개월'], ['all', '전체']];
  function normalizeTagReport(rp) {
    if (!rp || typeof rp !== 'object') return false;
    var changed = false;
    if (!Array.isArray(rp.tags)) { rp.tags = []; changed = true; }
    if (!rp.period) { rp.period = 'month'; changed = true; }
    var m = String(rp.metric || '');
    if (m === 'tag_category') { rp.metric = 'category'; m = 'category'; changed = true; }
    var nm = String(rp.name || '').trim();
    var expected = TAG_LABEL_METRIC[nm];
    if (expected && m !== expected) {
      // 제목이 유형 라벨(항목·추이·카드별·분류별)과 같은데 저장된 지표가 뒤바뀐 경우 제목 기준으로 일치시킨다.
      // 단, '분류별' 이름에 신규 지표 '분류별 추이'(category_trend)를 고른 경우엔 사용자가 고른 지표를 우선한다.
      if (!(m === 'category_trend' && expected === 'category')) { rp.metric = expected; m = expected; changed = true; }
    } else if (!TAG_METRIC_LABEL[m]) {
      rp.metric = 'tag_total'; m = 'tag_total'; changed = true;
    }
    if (rp.excludeCardTag != null && typeof rp.excludeCardTag !== 'boolean') { rp.excludeCardTag = !!rp.excludeCardTag; changed = true; }
    if (rp.categoryGroup != null && typeof rp.categoryGroup !== 'string') { rp.categoryGroup = String(rp.categoryGroup); changed = true; }
    if (rp.categoryId != null && typeof rp.categoryId !== 'string') { rp.categoryId = String(rp.categoryId); changed = true; }
    if (rp.categoryName != null && typeof rp.categoryName !== 'string') { rp.categoryName = String(rp.categoryName); changed = true; }
    if (rp.bookId != null && typeof rp.bookId !== 'string') { rp.bookId = ''; changed = true; }
    if (rp.bookId === 'all') { rp.bookId = ''; changed = true; }
    return changed;
  }
  function normalizeTagReports(cfg) {
    if (!cfg || !Array.isArray(cfg.groups)) return false;
    var changed = false;
    cfg.groups.forEach(function (g) {
      if (!g || typeof g !== 'object') return;
      if (g.bookId != null && typeof g.bookId !== 'string') { g.bookId = ''; changed = true; }
      if (g.bookId === 'all') { g.bookId = ''; changed = true; }
      if (!Array.isArray(g.reports)) { g.reports = []; changed = true; }
      g.reports.forEach(function (rp) { if (normalizeTagReport(rp)) changed = true; });
    });
    // 사용자가 삭제한 리포트를 다시 살리지 않는다 — 기본 시드는 tagReports 설정 자체가 없을 때(최초 1회)만 생성한다.
    return changed;
  }
  function tagReportsConfig() {
    var ex = settingsExtra();
    var changed = false;
    // 최초 1회(설정 자체가 아예 없을 때)만 기본 리포트 시드 — 삭제·빈 그룹 상태는 그대로 유지
    if (!ex.tagReports || !Array.isArray(ex.tagReports.groups)) { ex.tagReports = defaultTagReports(); changed = true; }
    if (normalizeTagReports(ex.tagReports)) changed = true;
    if (changed) {
      saveSettingsExtra();
      // 데모 모드에서는 localStorage 스토어에도 정리된 설정을 반영 (Supabase 모드에서는 DB 임의 쓰기 없이 메모리만 보정)
      if (!isSupabaseSession() && store) { try { localStorage.setItem(LS_STORE, JSON.stringify(store)); } catch (e) { /* ignore */ } }
    }
    return ex.tagReports;
  }
  // ---- 보고서 표시 가계부(bookId) 스코프 — ledger_settings.extra.tagReports 안에서만 저장(SQL 변경 없음) ----
  //   bookId 가 없거나 ''/'all' 이면 모든 가계부에 표시, 특정 가계부 id 면 그 가계부에서만 표시한다.
  //   그룹이 특정 가계부 전용이면 속한 리포트도 모두 그 가계부에서만 보인다(리포트 개별 bookId 무시).
  //   그룹이 '모든 가계부'일 때 리포트에 bookId 를 지정하면 그 리포트만 해당 가계부 전용이 된다.
  function normBookScope(v) {
    var s = String(v == null ? '' : v).trim();
    if (!s || s === 'all') return '';
    if (store && store.books && !store.books.some(function (b) { return b.id === s; })) return '';
    return s;
  }
  function bookScopeOf(obj) {
    if (!obj) return '';
    var b = obj.bookId;
    if (!b || typeof b !== 'string' || b === 'all') return '';
    if (store && store.books && store.books.length && !store.books.some(function (x) { return x.id === b; })) return '';
    return b;
  }
  function reportVisibleInBook(g, rp, bookId) {
    if (isAllBooks(bookId)) return true;
    var gs = bookScopeOf(g);
    if (gs) return gs === bookId;
    var rs = bookScopeOf(rp);
    return !rs || rs === bookId;
  }
  function groupVisibleInBook(g, bookId) {
    if (isAllBooks(bookId)) return true;
    var gs = bookScopeOf(g);
    if (gs) return gs === bookId;
    var rps = (g && g.reports) || [];
    if (!rps.length) return true;
    return rps.some(function (rp) { return reportVisibleInBook(g, rp, bookId); });
  }
  function hiddenReportEntries(groups, bookId) {
    if (isAllBooks(bookId)) return [];
    var out = [];
    (groups || []).forEach(function (g) {
      if (!g) return;
      var gs = bookScopeOf(g);
      if (gs && gs !== bookId) {
        var rpsG = (g.reports || []);
        if (!rpsG.length) out.push({ group: g, report: null, scopeBookId: gs, viaGroup: true });
        else rpsG.forEach(function (rp) { out.push({ group: g, report: rp, scopeBookId: gs, viaGroup: true }); });
        return;
      }
      (g.reports || []).forEach(function (rp) {
        var rs = bookScopeOf(rp);
        if (rs && rs !== bookId) out.push({ group: g, report: rp, scopeBookId: rs, viaGroup: false });
      });
    });
    return out;
  }
  function bookScopeOptionsHtml(selected) {
    var books = (store && store.books ? store.books : []).slice().sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); });
    return optionsHtml(books.map(function (b) { return [b.id, displayBookName(b)]; }), selected || '', '모든 가계부');
  }

  // ---- 7종 개편: 날짜별 내역 순서 · 카드 직접입력 텍스트 · 픽커 즐겨찾기 (ledger_settings.extra + localStorage) ----
  function dayOrderMap() {
    var ex = settingsExtra();
    if (!ex.dayOrder || typeof ex.dayOrder !== 'object' || Array.isArray(ex.dayOrder)) ex.dayOrder = {};
    return ex.dayOrder;
  }
  function cardTextMap() {
    var ex = settingsExtra();
    if (!ex.cardText || typeof ex.cardText !== 'object' || Array.isArray(ex.cardText)) ex.cardText = {};
    return ex.cardText;
  }
  function defaultCardFavNames() { return ['은호네이버', '은호삼성', '소이네이버', '모임카드']; }
  function pickerFavBucket(type) { return type === 'card' ? 'cards' : type === 'asset' ? 'assets' : 'categories'; }
  function pickerFavData() {
    var ex = settingsExtra();
    if (!ex.pickerFav || typeof ex.pickerFav !== 'object' || Array.isArray(ex.pickerFav)) ex.pickerFav = {};
    var pf = ex.pickerFav;
    if (!Array.isArray(pf.cards)) pf.cards = defaultCardFavNames().slice();
    if (!Array.isArray(pf.categories)) pf.categories = [];
    if (!Array.isArray(pf.assets)) pf.assets = [];
    return pf;
  }
  function pickerFavHas(type, key) {
    var list = pickerFavData()[pickerFavBucket(type)] || [];
    var nk = normKey(key);
    return list.some(function (x) { return normKey(x) === nk; });
  }
  function togglePickerFav(type, key) {
    var pf = pickerFavData();
    var prop = pickerFavBucket(type);
    var list = pf[prop].slice();
    var nk = normKey(key);
    var idx = -1;
    for (var i = 0; i < list.length; i++) { if (normKey(list[i]) === nk) { idx = i; break; } }
    if (idx >= 0) list.splice(idx, 1);
    else list.push(key);
    pf[prop] = list;
    saveSettingsExtra();
    persist();
  }

  // ===========================================================================
  // 1. 데모 데이터 (현재 달 · 전월 · 전전월 기준으로 결정적 생성)
  // ===========================================================================
  function buildDemoStore() {
    var rnd = mulberry32(20261219);

    var books = [
      { id: BOOK_SOEUN, name: '소은가게부', color: '#0f766e', sortOrder: 1, isDefault: true, description: '부부 공용 생활비 가계부' },
      { id: BOOK_FIXED, name: '고정지출', color: '#b45309', sortOrder: 2, isDefault: false, description: '매월 반복되는 고정비/보험/저축' },
      { id: BOOK_EUNHO, name: '은호', color: '#4338ca', sortOrder: 3, isDefault: false, description: '은호 개인 가계부' },
      { id: BOOK_SOI, name: '소이', color: '#be185d', sortOrder: 4, isDefault: false, description: '소이 개인 가계부' }
    ];

    var seedCats = [
      ['수입', '급여', 'income', false, 10], ['수입', '상여금', 'income', false, 11], ['수입', '부수입', 'income', false, 12], ['수입', '금융수익', 'income', false, 13], ['수입', '기타수입', 'income', false, 14],
      ['식비', '마트·장보기', 'expense', false, 20], ['식비', '외식', 'expense', false, 21], ['식비', '배달·간편식', 'expense', false, 22], ['식비', '카페·간식', 'expense', false, 23],
      ['생활', '통신비', 'expense', false, 30], ['생활', '공과금', 'expense', false, 31], ['생활', '생필품', 'expense', false, 32], ['생활', '정수기·렌탈', 'expense', false, 33], ['생활', '구독서비스', 'expense', false, 34],
      ['주거', '월세', 'expense', false, 40], ['주거', '관리비', 'expense', false, 41], ['주거', '수리·인테리어', 'expense', false, 42],
      ['교통', '주유', 'expense', false, 50], ['교통', '대중교통', 'expense', false, 51], ['교통', '택시', 'expense', false, 52], ['교통', '자동차유지', 'expense', false, 53],
      ['육아', '기저귀·분유', 'expense', false, 60], ['육아', '아동용품', 'expense', false, 61], ['육아', '병원·접종', 'expense', false, 62], ['육아', '교육·놀이', 'expense', false, 63],
      ['의료·건강', '병원', 'expense', false, 70], ['의료·건강', '약국', 'expense', false, 71], ['의료·건강', '건강기능식품', 'expense', false, 72],
      ['문화·여가', '구독·OTT', 'expense', false, 80], ['문화·여가', '여행', 'expense', false, 81], ['문화·여가', '취미', 'expense', false, 82],
      ['의류·미용', '의류', 'expense', false, 90], ['의류·미용', '미용', 'expense', false, 91],
      ['경조사', '축의·조의', 'expense', false, 100], ['경조사', '선물', 'expense', false, 101],
      ['보험', '종신보험', 'expense', true, 110], ['보험', '실손·건강보험', 'expense', false, 111], ['보험', '자동차보험', 'expense', false, 112],
      ['저축', '상조', 'transfer', true, 119], ['저축', '적금', 'transfer', true, 120], ['저축', '청약', 'transfer', true, 121], ['저축', '연금저축', 'transfer', true, 122],
      ['세금·공과', '세금', 'expense', false, 130], ['세금·공과', '벌금·과태료', 'expense', false, 131],
      ['기타', '기타지출', 'expense', false, 140]
    ];
    var categories = [];
    var catIndex = {};
    seedCats.forEach(function (row, i) {
      var c = { id: 'cat_' + (i + 1), bookId: null, parent: row[0], name: row[1], kind: row[2], savings: !!row[3], sortOrder: row[4], active: true };
      categories.push(c);
      catIndex[c.parent + '/' + c.name] = c;
    });

    var assets = [
      { id: 'as_1', name: '소이 계좌', type: 'bank_account', institution: '신한은행', accountMasked: '110-***-4821', initialBalance: 2650000, memo: '소이 급여 입금 계좌' },
      { id: 'as_2', name: '은호 계좌', type: 'bank_account', institution: '국민은행', accountMasked: '012-***-9034', initialBalance: 3920000, memo: '은호 급여 입금 계좌' },
      { id: 'as_3', name: '생활비 통장', type: 'bank_account', institution: '카카오뱅크', accountMasked: '3333-**-****', initialBalance: 1180000, memo: '생활비 전용' },
      { id: 'as_4', name: '비상금 적금', type: 'savings', institution: '신한은행', accountMasked: '230-***-1180', initialBalance: 5000000, memo: '6개월치 목표' },
      { id: 'as_5', name: '청약 통장', type: 'savings', institution: '국민은행', accountMasked: '004-***-7712', initialBalance: 2400000, memo: '주택청약' }
    ];

    var cards = [
      { id: 'cd_1', name: '소이신한', issuer: '신한', type: 'credit', last4: '4821', defaultBookId: BOOK_SOEUN, monthlyTarget: 400000, perfStartDay: 1, paymentDay: 14, instant: false, settlementAssetId: null, settlementDay: null, color: '#2563eb', memo: '생활비 메인 카드', sortOrder: 1 },
      { id: 'cd_2', name: '은호현대', issuer: '현대', type: 'credit', last4: '9034', defaultBookId: BOOK_EUNHO, monthlyTarget: 500000, perfStartDay: 1, paymentDay: 12, instant: false, settlementAssetId: null, settlementDay: null, color: '#0f766e', memo: '은호 개인 카드', sortOrder: 2 },
      { id: 'cd_3', name: '은호네이버', issuer: '네이버페이', type: 'instant', last4: null, defaultBookId: BOOK_EUNHO, monthlyTarget: 0, perfStartDay: 1, paymentDay: null, instant: true, settlementAssetId: 'as_2', settlementDay: 25, color: '#03c75a', memo: '네이버페이 즉시결제', sortOrder: 3 },
      { id: 'cd_4', name: '은호에너지', issuer: '기타', type: 'instant', last4: null, defaultBookId: BOOK_EUNHO, monthlyTarget: 0, perfStartDay: 1, paymentDay: null, instant: true, settlementAssetId: 'as_2', settlementDay: 20, color: '#f59e0b', memo: '에너지 즉시결제', sortOrder: 4 },
      { id: 'cd_5', name: '은호롯데', issuer: '롯데', type: 'instant', last4: '7777', defaultBookId: BOOK_EUNHO, monthlyTarget: 300000, perfStartDay: 1, paymentDay: null, instant: true, settlementAssetId: 'as_2', settlementDay: 25, color: '#dc2626', memo: '롯데 즉시결제', sortOrder: 5 },
      { id: 'cd_6', name: '은호행복', issuer: '하나', type: 'credit', last4: '6913', defaultBookId: BOOK_EUNHO, monthlyTarget: 0, perfStartDay: 1, paymentDay: null, instant: false, settlementAssetId: null, settlementDay: null, color: '#7c3aed', memo: '복지카드(연간 350만원)', sortOrder: 6 }
    ];

    var today = new Date();
    var todayS = ymd(today);
    var mk0 = monthKeyOf(today);
    var mk1 = addMonths(mk0, -1);
    var mk2 = addMonths(mk0, -2);

    var transactions = [];
    var seq = 0;

    function addTxn(o) {
      seq += 1;
      var c = o.catKey ? catIndex[o.catKey] : null;
      transactions.push({
        id: 'tx_' + seq,
        bookId: o.bookId,
        date: o.date,
        time: o.time || null,
        kind: o.kind,
        amount: Math.round(o.amount),
        categoryId: c ? c.id : null,
        assetId: o.assetId || null,
        toAssetId: o.toAssetId || null,
        cardId: o.cardId || null,
        merchant: o.merchant || '',
        memo: o.memo || '',
        tags: o.tags || [],
        instant: !!o.instant,
        settlementStatus: o.instant ? (o.settled ? 'settled' : 'unsettled') : 'none',
        settledDate: o.instant && o.settled ? (o.settledDate || null) : null,
        recurringRuleId: o.recurringRuleId || null,
        source: o.source || 'manual',
        ingestHash: null,
        rawSms: null,
        importBatchId: null,
        createdAt: new Date().toISOString()
      });
    }

    function monthDate(mk, day) {
      var dd = Math.min(day, daysInMonth(mk));
      var s = mk + '-' + pad2(dd);
      if (s > todayS) return null;
      return s;
    }

    var months = [mk2, mk1, mk0];

    // --- 소은가게부 (생활비) ---
    var householdItems = [
      [2, '식비/마트·장보기', '이마트 장보기', 92000, 'card1', ['장보기'], '11:20'],
      [4, '식비/외식', '김밥천국', 12000, 'asset3', ['점심'], '12:30'],
      [4, '식비/카페·간식', '스타벅스', 5600, 'card1', ['카페'], '15:10'],
      [6, '육아/기저귀·분유', '쿠팡 기저귀', 68400, 'card1', ['육아', '온라인'], '10:05'],
      [6, '식비/배달·간편식', '배달의민족', 27500, 'card1', ['배달'], '19:40'],
      [7, '교통/대중교통', '지하철·버스', 1550, 'asset3', [], '08:45'],
      [8, '식비/마트·장보기', '컬리 장보기', 41800, 'card1', ['장보기', '온라인'], '21:15'],
      [9, '생활/생필품', '다이소', 8000, 'asset3', [], '16:00'],
      [10, '식비/카페·간식', '메가커피', 2500, 'asset3', ['카페'], '09:30'],
      [11, '육아/아동용품', '육아용품점', 24900, 'card1', ['육아'], '14:20'],
      [11, '식비/외식', '해장국', 9000, 'asset3', ['점심'], '12:10'],
      [12, '교통/주유', 'GS칼텍스', 70000, 'card1', ['주유'], '18:05'],
      [13, '식비/배달·간편식', '쿠팡이츠', 19800, 'card1', ['배달'], '20:05'],
      [13, '의료·건강/약국', '약국', 6500, 'asset3', [], '10:40'],
      [14, '문화·여가/취미', '키즈카페', 18000, 'card1', ['육아', '주말'], '15:30'],
      [15, '식비/외식', '이자카야', 48000, 'card1', ['저녁'], '21:20'],
      [16, '생활/생필품', '쿠팡 생필품', 23400, 'card1', ['온라인'], '11:00'],
      [16, '육아/기저귀·분유', '분유', 32000, 'asset3', ['육아'], '17:10'],
      [17, '교통/택시', '택시', 14200, 'card1', [], '22:40'],
      [17, '식비/카페·간식', '스타벅스', 6100, 'card1', ['카페'], '14:00'],
      [18, '의류·미용/미용', '미용실', 35000, 'card1', [], '13:30'],
      [18, '식비/마트·장보기', '홈플러스', 52100, 'card1', ['장보기'], '18:20'],
      [19, '식비/외식', '칼국수', 11000, 'asset3', ['점심'], '12:00'],
      [20, '문화·여가/여행', '영화관', 28000, 'card1', ['주말'], '19:00'],
      [21, '육아/병원·접종', '소아과', 8000, 'asset3', ['육아'], '10:30'],
      [22, '식비/마트·장보기', '이마트 장보기', 76300, 'card1', ['장보기'], '11:10'],
      [23, '식비/카페·간식', '스타벅스', 5900, 'card1', ['카페'], '15:20'],
      [24, '식비/배달·간편식', '배달의민족', 23900, 'card1', ['배달'], '19:50'],
      [25, '식비/외식', '가족 외식', 62000, 'card1', ['가족'], '18:40'],
      [26, '생활/생필품', '다이소', 5500, 'asset3', [], '16:30'],
      [27, '교통/주유', 'GS칼텍스', 65000, 'card1', ['주유'], '18:15'],
      [28, '경조사/축의·조의', '축의금', 100000, 'asset3', ['경조사'], '12:00']
    ];

    months.forEach(function (mk) {
      var salaryDate = monthDate(mk, 10);
      if (salaryDate) addTxn({ bookId: BOOK_SOEUN, date: salaryDate, time: '09:00', kind: 'income', amount: 3200000, catKey: '수입/급여', assetId: 'as_1', merchant: '급여 (소이)', tags: ['급여'] });
      var eunhoSalaryDate = monthDate(mk, 25);
      if (eunhoSalaryDate) addTxn({ bookId: BOOK_SOEUN, date: eunhoSalaryDate, time: '09:00', kind: 'income', amount: 4100000, catKey: '수입/급여', assetId: 'as_2', merchant: '급여 (은호)', tags: ['급여'] });
      var sideDate = monthDate(mk, 5);
      if (sideDate) addTxn({ bookId: BOOK_SOEUN, date: sideDate, time: '13:00', kind: 'income', amount: Math.round((30000 + rnd() * 30000) / 1000) * 1000, catKey: '수입/부수입', assetId: 'as_3', merchant: '중고거래', tags: ['중고'] });

      householdItems.forEach(function (it) {
        var ds = monthDate(mk, it[0]);
        if (!ds) return;
        var base = it[3];
        var jitter = base >= 20000 ? Math.round(base * (0.88 + rnd() * 0.24) / 100) * 100 : base;
        addTxn({
          bookId: BOOK_SOEUN, date: ds, time: it[6], kind: 'expense', amount: jitter, catKey: it[1],
          cardId: it[4] === 'card1' ? 'cd_1' : null,
          assetId: it[4] === 'asset3' ? 'as_3' : null,
          merchant: it[2], tags: it[5]
        });
      });
    });

    // --- 고정지출 ---
    var recurringDefs = [
      { id: 'rec_1', name: '월세', day: 1, amount: 600000, catKey: '주거/월세', assetId: 'as_2', autoPost: false, tags: ['고정'] },
      { id: 'rec_2', name: '관리비', day: 1, amount: 180000, catKey: '주거/관리비', assetId: 'as_3', autoPost: false, tags: ['고정'], jitter: true },
      { id: 'rec_3', name: '적금 자동이체', day: 3, amount: 500000, kind: 'transfer', catKey: '저축/적금', assetId: 'as_2', toAssetId: 'as_4', autoPost: true, tags: ['저축'] },
      { id: 'rec_4', name: '청약 자동이체', day: 3, amount: 100000, kind: 'transfer', catKey: '저축/청약', assetId: 'as_2', toAssetId: 'as_5', autoPost: true, tags: ['저축'] },
      { id: 'rec_4b', name: '상조 자동이체', day: 3, amount: 100000, kind: 'transfer', catKey: '저축/상조', assetId: 'as_2', autoPost: true, tags: ['저축'] },
      { id: 'rec_5', name: '종신보험', day: 5, amount: 85000, catKey: '보험/종신보험', assetId: 'as_2', autoPost: true, tags: ['보험'] },
      { id: 'rec_6', name: '실손의료비보험', day: 8, amount: 48000, catKey: '보험/실손·건강보험', assetId: 'as_2', autoPost: false, tags: ['보험'] },
      { id: 'rec_7', name: '통신비', day: 10, amount: 55000, catKey: '생활/통신비', assetId: 'as_3', autoPost: false, tags: ['고정'] },
      { id: 'rec_8', name: '정수기 렌탈', day: 12, amount: 39900, catKey: '생활/정수기·렌탈', assetId: 'as_3', autoPost: false, tags: ['고정'] },
      { id: 'rec_9', name: '넷플릭스', day: 15, amount: 17000, catKey: '문화·여가/구독·OTT', cardId: 'cd_1', autoPost: false, tags: ['구독'] },
      { id: 'rec_10', name: '자동차보험', day: 20, amount: 62000, catKey: '보험/자동차보험', assetId: 'as_2', autoPost: false, tags: ['보험'] },
      { id: 'rec_11', name: '클라우드 구독', day: 25, amount: 11000, catKey: '생활/구독서비스', cardId: 'cd_1', autoPost: false, tags: ['구독'] }
    ];

    months.forEach(function (mk) {
      recurringDefs.forEach(function (r) {
        var ds = monthDate(mk, r.day);
        if (!ds) return;
        var amt = r.jitter ? Math.round(r.amount * (0.9 + rnd() * 0.2) / 100) * 100 : r.amount;
        addTxn({
          bookId: BOOK_FIXED, date: ds, time: '08:00', kind: r.kind || 'expense', amount: amt, catKey: r.catKey,
          assetId: r.assetId || null, toAssetId: r.toAssetId || null, cardId: r.cardId || null, merchant: r.name, tags: r.tags,
          recurringRuleId: r.id, source: 'recurring'
        });
      });
    });

    var recurring = recurringDefs.map(function (r) {
      var c = catIndex[r.catKey];
      return {
        id: r.id, bookId: BOOK_FIXED, name: r.name, kind: r.kind || 'expense', amount: r.amount, categoryId: c.id,
        assetId: r.assetId || null, toAssetId: r.toAssetId || null, cardId: r.cardId || null, dayOfMonth: r.day, intervalMonths: 1,
        startMonth: mk2 + '-01', endMonth: null, autoPost: !!r.autoPost, tags: r.tags || [], memo: '',
        active: true
      };
    });

    // --- 은호 개인 ---
    var eunhoItems = [
      [2, '식비/카페·간식', '메가커피', 2000, 'cd3', ['카페'], '09:10'],
      [3, '생활/생필품', 'GS25', 4500, 'cd3', ['편의점'], '22:15'],
      [5, '생활/공과금', '에너지 요금', 34500, 'cd4', [], '10:00'],
      [6, '식비/외식', '김밥천국', 9000, 'cd3', ['점심'], '12:20'],
      [7, '교통/대중교통', '지하철·버스', 1500, 'cd3', [], '08:30'],
      [8, '식비/카페·간식', '스타벅스', 6100, 'cd3', ['카페'], '14:40'],
      [9, '문화·여가/취미', '스팀 게임', 22000, 'cd2', ['취미'], '21:00'],
      [10, '식비/배달·간편식', '배달의민족', 21000, 'cd5', ['배달'], '19:30'],
      [11, '교통/택시', '택시', 11300, 'cd3', [], '23:05'],
      [12, '식비/카페·간식', '스타벅스', 5600, 'cd3', ['카페'], '15:00'],
      [13, '교통/주유', 'GS칼텍스', 60000, 'cd2', ['주유'], '18:10'],
      [14, '교통/주유', 'LPG 충전', 41000, 'cd4', ['주유'], '17:40'],
      [15, '식비/외식', '돈까스', 13000, 'cd3', ['점심'], '12:15'],
      [16, '생활/생필품', '다이소', 6000, 'cd3', [], '16:20'],
      [17, '식비/배달·간편식', '쿠팡이츠', 18900, 'cd5', ['배달'], '20:10'],
      [18, '생활/생필품', '쿠팡', 39900, 'cd5', ['온라인'], '11:30'],
      [19, '의료·건강/약국', '약국', 4500, 'cd2', [], '10:10'],
      [20, '식비/카페·간식', '메가커피', 2500, 'cd3', ['카페'], '09:20'],
      [21, '문화·여가/취미', '취미용품', 29000, 'cd2', ['취미'], '15:30'],
      [22, '식비/외식', '분식', 8500, 'cd3', ['점심'], '12:30'],
      [23, '교통/대중교통', '지하철·버스', 1550, 'cd3', [], '08:40'],
      [24, '식비/배달·간편식', '배달의민족', 24500, 'cd5', ['배달'], '19:45'],
      [25, '생활/생필품', 'GS25', 5300, 'cd3', ['편의점'], '21:30'],
      [26, '문화·여가/취미', '영화 예매', 15000, 'cd2', ['주말'], '20:00'],
      [27, '식비/카페·간식', '스타벅스', 6100, 'cd3', ['카페'], '14:20']
    ];

    months.forEach(function (mk) {
      var sideDate = monthDate(mk, 15);
      if (sideDate) addTxn({ bookId: BOOK_EUNHO, date: sideDate, time: '11:00', kind: 'income', amount: 250000, catKey: '수입/부수입', assetId: 'as_2', merchant: '부수입', tags: ['부수입'] });
      var settled = mk !== mk0;
      eunhoItems.forEach(function (it) {
        var ds = monthDate(mk, it[0]);
        if (!ds) return;
        var cardId = it[4] === 'cd2' ? 'cd_2' : it[4] === 'cd3' ? 'cd_3' : it[4] === 'cd4' ? 'cd_4' : 'cd_5';
        var card = cards.filter(function (c) { return c.id === cardId; })[0];
        var instant = !!card.instant;
        addTxn({
          bookId: BOOK_EUNHO, date: ds, time: it[6], kind: 'expense', amount: it[3], catKey: it[1], cardId: cardId,
          merchant: it[2], tags: it[5], instant: instant, settled: instant && settled, settledDate: instant && settled ? (mk + '-25') : null
        });
      });
    });

    // --- 소이 개인 ---
    var soiItems = [
      [2, '식비/카페·간식', '메가커피', 2800, 'asset1', ['카페'], '09:20'],
      [3, '육아/기저귀·분유', '분유 보충', 32000, 'card1', ['육아'], '11:10'],
      [5, '식비/외식', '김밥천국', 9500, 'asset1', ['점심'], '12:25'],
      [6, '의료·건강/병원', '산부인과', 12000, 'card1', ['건강'], '10:40'],
      [7, '교통/대중교통', '지하철·버스', 1500, 'asset1', [], '08:50'],
      [8, '식비/카페·간식', '스타벅스', 6100, 'card1', ['카페'], '14:35'],
      [9, '의류·미용/미용', '미용실', 30000, 'card1', [], '13:00'],
      [10, '식비/마트·장보기', '컬리 장보기', 38600, 'card1', ['장보기', '온라인'], '20:40'],
      [11, '육아/아동용품', '육아용품점', 18900, 'card1', ['육아'], '15:15'],
      [12, '생활/생필품', '다이소', 7000, 'asset1', [], '16:05'],
      [13, '문화·여가/취미', '키즈카페', 16000, 'card1', ['육아'], '14:50'],
      [14, '식비/배달·간편식', '배달의민족', 21500, 'card1', ['배달'], '19:25'],
      [15, '식비/외식', '파스타집', 32000, 'card1', ['저녁'], '19:40'],
      [16, '의료·건강/약국', '약국', 5800, 'asset1', [], '11:30'],
      [17, '식비/카페·간식', '스타벅스', 5600, 'card1', ['카페'], '15:00'],
      [18, '생활/생필품', '쿠팡 생필품', 19800, 'card1', ['온라인'], '10:20'],
      [19, '교통/택시', '택시', 13200, 'card1', [], '21:50'],
      [20, '육아/병원·접종', '소아과', 8000, 'asset1', ['육아'], '10:15'],
      [21, '식비/마트·장보기', '이마트 장보기', 58200, 'card1', ['장보기'], '11:00'],
      [22, '문화·여가/구독·OTT', '구독 서비스', 9900, 'card1', ['구독'], '09:05'],
      [23, '식비/카페·간식', '메가커피', 2500, 'asset1', ['카페'], '09:35'],
      [24, '경조사/선물', '선물 구입', 25000, 'card1', ['경조사'], '16:40'],
      [25, '식비/배달·간편식', '쿠팡이츠', 17900, 'card1', ['배달'], '19:55'],
      [26, '생활/생필품', 'GS25', 4800, 'asset1', ['편의점'], '21:20'],
      [27, '식비/카페·간식', '스타벅스', 5900, 'card1', ['카페'], '14:10']
    ];
    months.forEach(function (mk) {
      var sideDate = monthDate(mk, 20);
      if (sideDate) addTxn({ bookId: BOOK_SOI, date: sideDate, time: '10:00', kind: 'income', amount: 150000, catKey: '수입/부수입', assetId: 'as_1', merchant: '부수입', tags: ['부수입'] });
      soiItems.forEach(function (it) {
        var ds = monthDate(mk, it[0]);
        if (!ds) return;
        addTxn({
          bookId: BOOK_SOI, date: ds, time: it[6], kind: 'expense', amount: it[3], catKey: it[1],
          cardId: it[4] === 'card1' ? 'cd_1' : null,
          assetId: it[4] === 'asset1' ? 'as_1' : null,
          merchant: it[2], tags: it[5]
        });
      });
    });

    // --- 예산 ---
    var budgets = [];
    var bSeq = 0;
    function addBudget(bookId, month, catKey, amount) {
      bSeq += 1;
      budgets.push({ id: 'bud_' + bSeq, bookId: bookId, categoryId: catKey ? catIndex[catKey].id : null, month: month, amount: amount });
    }
    [mk1, mk0].forEach(function (mk) {
      addBudget(BOOK_SOEUN, mk, null, 1850000);
      addBudget(BOOK_SOEUN, mk, '식비/마트·장보기', 300000);
      addBudget(BOOK_SOEUN, mk, '식비/외식', 180000);
      addBudget(BOOK_SOEUN, mk, '식비/배달·간편식', 120000);
      addBudget(BOOK_SOEUN, mk, '식비/카페·간식', 60000);
      addBudget(BOOK_SOEUN, mk, '생활/생필품', 80000);
      addBudget(BOOK_SOEUN, mk, '육아/기저귀·분유', 250000);
      addBudget(BOOK_SOEUN, mk, '육아/아동용품', 100000);
      addBudget(BOOK_SOEUN, mk, '교통/주유', 180000);
      addBudget(BOOK_SOEUN, mk, '문화·여가/취미', 80000);
      addBudget(BOOK_SOEUN, mk, '의류·미용/미용', 60000);
      addBudget(BOOK_SOEUN, mk, '경조사/축의·조의', 120000);

      addBudget(BOOK_FIXED, mk, null, 1950000);
      addBudget(BOOK_FIXED, mk, '주거/월세', 600000);
      addBudget(BOOK_FIXED, mk, '주거/관리비', 220000);
      addBudget(BOOK_FIXED, mk, '저축/적금', 500000);
      addBudget(BOOK_FIXED, mk, '저축/청약', 100000);
      addBudget(BOOK_FIXED, mk, '보험/종신보험', 85000);
      addBudget(BOOK_FIXED, mk, '보험/실손·건강보험', 48000);
      addBudget(BOOK_FIXED, mk, '생활/통신비', 60000);
      addBudget(BOOK_FIXED, mk, '생활/정수기·렌탈', 40000);
      addBudget(BOOK_FIXED, mk, '문화·여가/구독·OTT', 20000);

      addBudget(BOOK_EUNHO, mk, null, 760000);
      addBudget(BOOK_EUNHO, mk, '식비/카페·간식', 60000);
      addBudget(BOOK_EUNHO, mk, '식비/배달·간편식', 100000);
      addBudget(BOOK_EUNHO, mk, '교통/주유', 150000);
      addBudget(BOOK_EUNHO, mk, '생활/생필품', 100000);
      addBudget(BOOK_EUNHO, mk, '문화·여가/취미', 90000);

      addBudget(BOOK_SOI, mk, null, 650000);
      addBudget(BOOK_SOI, mk, '식비/카페·간식', 60000);
      addBudget(BOOK_SOI, mk, '식비/마트·장보기', 150000);
      addBudget(BOOK_SOI, mk, '육아/기저귀·분유', 200000);
      addBudget(BOOK_SOI, mk, '육아/아동용품', 80000);
      addBudget(BOOK_SOI, mk, '의류·미용/미용', 50000);
    });

    // --- TODO / 메모 ---
    var todos = [
      { id: 'todo_1', title: '아기 예방접종 예약 확인', dueDate: ymd(addDays(today, 3)), priority: 1, done: false, bookId: BOOK_SOEUN, tags: ['육아'], memo: '소아과 전화', createdAt: new Date().toISOString() },
      { id: 'todo_2', title: '자동차 보험 갱신 견적 비교', dueDate: ymd(addDays(today, 10)), priority: 2, done: false, bookId: BOOK_FIXED, tags: ['보험'], memo: '', createdAt: new Date().toISOString() },
      { id: 'todo_3', title: '은호네이버 즉시결제 정산 확인', dueDate: ymd(addDays(today, 6)), priority: 2, done: false, bookId: BOOK_EUNHO, tags: ['카드'], memo: '25일 정산', createdAt: new Date().toISOString() },
      { id: 'todo_4', title: '12월 카드 실적 계산', dueDate: ymd(addDays(today, -2)), priority: 3, done: true, doneAt: new Date().toISOString(), bookId: BOOK_SOEUN, tags: ['카드'], memo: '', createdAt: new Date().toISOString() }
    ];
    var memos = [
      { id: 'memo_1', title: '생활비 규칙', body: '식비는 주 1회 마트 장보기로 몰아서. 배달은 주 2회까지.', pinned: true, bookId: BOOK_SOEUN, tags: ['규칙'], createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() },
      { id: 'memo_2', title: '비상금 통장', body: '비상금 적금은 손대지 않기. 목표는 6개월치 생활비.', pinned: false, bookId: BOOK_SOEUN, tags: ['저축'], createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() },
      { id: 'memo_3', title: '함쓰 이관 메모', body: '1999.01.01 - 9999.12.31 전체 기간 Excel 내려받아 설정 → Excel 백업에서 가져오기.', pinned: false, bookId: BOOK_FIXED, tags: ['이관'], createdAt: new Date().toISOString(), updatedAt: new Date().toISOString() }
    ];

    // --- 문자 규칙 ---
    var smsRules = [
      { id: 'sms_1', name: '정수기 렌탈 문자 제외', ruleType: 'exclude', matchMode: 'contains', pattern: '정수기', replacement: '', targetField: 'raw', priority: 10, active: true, note: '정수기 렌탈 결제 문자는 자동 반영하지 않음' },
      { id: 'sms_2', name: '스타벅스 표기 통일', ruleType: 'replace', matchMode: 'contains', pattern: '스타벅스', replacement: '카페 스타벅스', targetField: 'raw', priority: 20, active: true, note: '가맹점 앞에 카테고리 힌트를 붙임' },
      { id: 'sms_3', name: 'GS25 표기 통일', ruleType: 'replace', matchMode: 'regex', pattern: 'GS\\d{2}', replacement: '편의점 GS25', targetField: 'raw', priority: 30, active: true, note: '정규식 치환 예시' },
      { id: 'sms_4', name: '쿠팡 가맹점 표기', ruleType: 'replace', matchMode: 'contains', pattern: '쿠팡', replacement: '온라인쇼핑 쿠팡', targetField: 'merchant', priority: 40, active: true, note: '파싱 후 가맹점에만 적용' },
      { id: 'sms_5', name: '주차 알림 제외 (예시)', ruleType: 'exclude', matchMode: 'contains', pattern: '주차', replacement: '', targetField: 'raw', priority: 50, active: false, note: '꺼 둔 규칙 예시' }
    ];

    return {
      version: 1,
      settings: { householdName: '우리 가계부', monthStartDay: 1, weekStartDow: 0, currency: 'KRW', subCurrency: 'USD', timezone: 'Asia/Seoul', extra: {} },
      books: books, categories: categories, assets: assets, cards: cards, transactions: transactions,
      budgets: budgets, recurring: recurring, smsRules: smsRules, todos: todos, memos: memos,
      importBatches: []
    };
  }

  // ===========================================================================
  // 2. 상태 · 저장소 · 세션
  // ===========================================================================
  var store = null;
  var pendingConfirm = null;
  var importPreview = null;

  var ui = {
    screen: 'login',
    loginTab: 'supabase',
    view: 'calendar',
    settingsTab: '',
    masterTab: 'categories',
    catOrderEdit: false,
    bookId: loadUiBook() || BOOK_SOEUN,
    month: monthKeyOf(new Date()),
    selectedDate: todayYMD(),
    dailyDate: todayYMD(),
    search: { from: '', to: '', q: '', category: '', tag: '', card: '', registrant: '', min: '', max: '', scope: 'book' },
    statsKind: 'expense',
    statsLevel: 'group',
    statsMode: 'breakdown',
    statsUsers: { '소이': true, '은호': true },
    statsDrill: null,
    catDrill: null,
    catTrendDrill: null,
    settleDrill: null,
    tagPeriod: 'month',
    tagReportTab: 'category',
    tagReportEdit: false,
    cardBoardFilter: 'all',
    recKind: 'all',
    recStatus: 'all',
    select: { on: false, scope: 'day', ids: [] },
    dayEdit: false,
    memoSort: 'desc',
    summaryOpts: loadSummaryOpts()
  };
  function defaultSummaryOpts() { return { income: true, expense: true, savings: true, total: true }; }
  function loadSummaryOpts() {
    var base = defaultSummaryOpts();
    try {
      var raw = JSON.parse(localStorage.getItem(LS_SUMMARY_OPTS) || 'null');
      if (raw && typeof raw === 'object') Object.keys(base).forEach(function (k) { if (typeof raw[k] === 'boolean') base[k] = raw[k]; });
    } catch (e) { /* ignore */ }
    return base;
  }
  function saveSummaryOpts() {
    try { localStorage.setItem(LS_SUMMARY_OPTS, JSON.stringify(summaryOpts())); } catch (e) { /* ignore */ }
  }
  function summaryOpts() {
    if (!ui.summaryOpts) ui.summaryOpts = defaultSummaryOpts();
    return ui.summaryOpts;
  }
  var txEntry = null;
  var txEditCalc = null;
  var recCalc = null;
  var txPicker = null;
  var memoEditorState = null;   // { id, origin: 'list'|'app', initial: { title, body, pinned, bookId, tags } }
  var memoConfirmMode = null;   // 'discard' | 'delete'

  function loadStore() {
    try {
      var raw = localStorage.getItem(LS_STORE);
      if (raw) {
        var parsed = JSON.parse(raw);
        if (parsed && parsed.transactions && parsed.books && parsed.categories) return parsed;
      }
    } catch (e) { /* ignore */ }
    var fresh = buildDemoStore();
    try { localStorage.setItem(LS_STORE, JSON.stringify(fresh)); } catch (e) { /* ignore */ }
    return fresh;
  }
  function persist() {
    if (isSupabaseSession()) { return scheduleSupabaseSync(); }
    try { localStorage.setItem(LS_STORE, JSON.stringify(store)); } catch (e) { /* ignore */ }
    return Promise.resolve();
  }
  function loadSession() {
    try { return JSON.parse(localStorage.getItem(LS_SESSION) || 'null'); } catch (e) { return null; }
  }
  function saveSession(s) { try { localStorage.setItem(LS_SESSION, JSON.stringify(s)); } catch (e) { /* ignore */ } }
  function clearSession() { try { localStorage.removeItem(LS_SESSION); } catch (e) { /* ignore */ } }
  function loadSupaCfg() { try { return JSON.parse(localStorage.getItem(LS_SUPA) || '{}'); } catch (e) { return {}; } }
  function saveSupaCfg(c) { try { localStorage.setItem(LS_SUPA, JSON.stringify(c)); } catch (e) { /* ignore */ } }

  var session = null;

  // ===========================================================================
  // 2-B. Supabase REST 연동 — ledger_* 12종 CRUD · 토큰 자동 갱신 · 동기화
  // ===========================================================================
  var SYNC_STATE = { inFlight: false, dirty: false, pending: false, refreshing: false, timer: null, lastSyncAt: 0, loginNotice: '', listenersBound: false };
  // ---- Supabase Realtime (postgres_changes) — 실시간 구독 + 30초 백업 폴링 ----
  var SYNC_POLL_MS = 30000;              // 백업 폴링 주기(Realtime 미구독·끊김·놓친 이벤트 보완)
  var REALTIME_DEBOUNCE_MS = 350;        // 연속 변경 이벤트를 묶어 재조회 1회로 합침
  var REALTIME_HEARTBEAT_MS = 25000;     // Phoenix heartbeat 주기
  var REALTIME_JOIN_TIMEOUT_MS = 10000;  // phx_join 응답 대기 한도
  var REALTIME_RECONNECT_BASE_MS = 1000; // 재연결 지수 백오프 시작값
  var REALTIME_RECONNECT_MAX_MS = 30000;
  var REALTIME_TABLES = [
    'ledger_settings', 'ledger_books', 'ledger_categories', 'ledger_assets', 'ledger_cards',
    'ledger_recurring_rules', 'ledger_import_batches', 'ledger_transactions', 'ledger_budgets',
    'ledger_sms_rules', 'ledger_todos', 'ledger_memos', 'ledger_members'
  ];
  var REALTIME = {
    channel: 'couple-household-sync', ws: null, joined: false, status: 'idle',
    refSeq: 0, joinRef: null, joinTimer: null,
    heartbeatTimer: null, heartbeatPendingRef: null,
    reconnectTimer: null, reconnectAttempt: 0,
    debounceTimer: null, events: 0, lastEventAt: 0, generation: 0
  };
  var lastSynced = null;          // 마지막으로 DB와 일치한다고 확인된 스냅샷
  var txExtraColsEnabled = true;  // 확장 컬럼(할부·보조통화·등록자) 지원 여부 (없으면 자동 감지해 제외)
  var settingsExtraEnabled = true; // ledger_settings.extra 컬럼 지원 여부 (v1 DB면 localStorage fallback 사용)

  function supaCfg() {
    var c = loadSupaCfg();
    return {
      url: String(c.projectUrl || DEFAULT_SUPA_URL).replace(/\/+$/, ''),
      key: String(c.publishableKey || c.anonKey || DEFAULT_SUPA_KEY)
    };
  }
  function isSupabaseSession() { return !!(session && session.mode === 'supabase' && session.accessToken); }
  function numOrNull(v) { return (v === '' || v == null || !isFinite(Number(v))) ? null : Number(v); }
  function txtOrNull(v) { var s = v == null ? '' : String(v); return s === '' ? null : s; }
  function arrOf(v) { return Array.isArray(v) ? v : []; }

  var TABLE_DEFS = [
    { key: 'books', table: 'ledger_books', order: 'sort_order.asc',
      toDb: function (b) { return { id: b.id, name: b.name, description: txtOrNull(b.description), color: b.color || '#0f766e', sort_order: Number(b.sortOrder) || 0, is_default: !!b.isDefault, is_active: b.active !== false }; },
      fromDb: function (r) { return { id: r.id, name: r.name, description: r.description || '', color: r.color || '#0f766e', sortOrder: Number(r.sort_order) || 0, isDefault: !!r.is_default, active: r.is_active !== false }; } },
    { key: 'categories', table: 'ledger_categories', order: 'sort_order.asc',
      toDb: function (c) { return { id: c.id, book_id: c.bookId || null, parent_name: c.parent || '기타', name: c.name, kind: c.kind || 'expense', is_savings_or_insurance: !!c.savings, sort_order: Number(c.sortOrder) || 0, is_active: c.active !== false }; },
      fromDb: function (r) { return { id: r.id, bookId: r.book_id || null, parent: r.parent_name || '기타', name: r.name, kind: r.kind || 'expense', savings: !!r.is_savings_or_insurance, sortOrder: Number(r.sort_order) || 0, active: r.is_active !== false }; } },
    { key: 'assets', table: 'ledger_assets', order: 'sort_order.asc',
      toDb: function (a) { return { id: a.id, name: a.name, asset_type: a.type || 'bank_account', institution: txtOrNull(a.institution), account_masked: txtOrNull(a.accountMasked), initial_balance: Number(a.initialBalance) || 0, currency: 'KRW', is_active: a.active !== false, sort_order: Number(a.sortOrder) || 0, memo: txtOrNull(a.memo) }; },
      fromDb: function (r) { return { id: r.id, name: r.name, type: r.asset_type || 'bank_account', institution: r.institution || '', accountMasked: r.account_masked || '', initialBalance: Number(r.initial_balance) || 0, sortOrder: Number(r.sort_order) || 0, memo: r.memo || '' }; } },
    { key: 'cards', table: 'ledger_cards', order: 'sort_order.asc',
      toDb: function (c) { return { id: c.id, name: c.name, issuer: txtOrNull(c.issuer), card_type: c.type || 'credit', last4: c.last4 || null, default_book_id: c.defaultBookId || null, monthly_target_amount: Number(c.monthlyTarget) || 0, performance_start_day: Number(c.perfStartDay) || 1, payment_day: numOrNull(c.paymentDay), is_instant_settlement: !!(c.instant || c.is_instant_settlement), settlement_asset_id: c.settlementAssetId || null, settlement_day: numOrNull(c.settlementDay), color: c.color || '#334155', memo: txtOrNull(c.memo), sort_order: Number(c.sortOrder) || 0, is_active: c.active !== false }; },
      fromDb: function (r) { return { id: r.id, name: r.name, issuer: r.issuer || '기타', type: r.card_type || 'credit', last4: r.last4 || null, defaultBookId: r.default_book_id || null, monthlyTarget: Number(r.monthly_target_amount) || 0, perfStartDay: Number(r.performance_start_day) || 1, paymentDay: r.payment_day == null ? null : Number(r.payment_day), instant: !!r.is_instant_settlement, settlementAssetId: r.settlement_asset_id || null, settlementDay: r.settlement_day == null ? null : Number(r.settlement_day), color: r.color || '#334155', memo: r.memo || '', sortOrder: Number(r.sort_order) || 0, active: r.is_active !== false }; } },
    { key: 'recurring', table: 'ledger_recurring_rules', order: 'day_of_month.asc',
      toDb: function (r) { return { id: r.id, book_id: r.bookId || BOOK_FIXED, name: r.name, kind: r.kind || 'expense', amount: Number(r.amount) || 0, category_id: r.categoryId || null, asset_id: r.assetId || null, to_asset_id: r.toAssetId || null, card_id: r.cardId || null, day_of_month: Number(r.dayOfMonth) || 1, interval_months: Number(r.intervalMonths) || 1, start_month: String(r.startMonth || (monthKeyOf(new Date()) + '-01')).slice(0, 8) + '01', end_month: r.endMonth || null, auto_post: !!r.autoPost, tags: arrOf(r.tags), memo: txtOrNull(r.memo), is_active: r.active !== false }; },
      fromDb: function (r) { return { id: r.id, bookId: r.book_id, name: r.name, kind: r.kind || 'expense', amount: Number(r.amount) || 0, categoryId: r.category_id || null, assetId: r.asset_id || null, toAssetId: r.to_asset_id || null, cardId: r.card_id || null, dayOfMonth: Number(r.day_of_month) || 1, intervalMonths: Number(r.interval_months) || 1, startMonth: r.start_month ? String(r.start_month).slice(0, 10) : null, endMonth: r.end_month ? String(r.end_month).slice(0, 10) : null, autoPost: !!r.auto_post, tags: arrOf(r.tags), memo: r.memo || '', active: r.is_active !== false }; } },
    { key: 'importBatches', table: 'ledger_import_batches', order: 'created_at.desc',
      toDb: function (b) { var src = ['couple_ledger_backup', 'hansseu_excel', 'other'].indexOf(b.source) >= 0 ? b.source : 'other'; return { id: b.id, file_name: b.fileName || 'import.xlsx', source: src, row_count: Number(b.rowCount) || 0, inserted_count: Number(b.inserted) || 0, skipped_count: Number(b.skipped) || 0, error_count: Number(b.errorCount) || 0, status: b.status || 'completed', options: { created: b.created || {} }, created_at: b.at || new Date().toISOString() }; },
      fromDb: function (r) { return { id: r.id, fileName: r.file_name, source: r.source, at: r.created_at ? new Date(r.created_at).toISOString() : null, rowCount: Number(r.row_count) || 0, inserted: Number(r.inserted_count) || 0, skipped: Number(r.skipped_count) || 0, created: (r.options && r.options.created) || null }; } },
    { key: 'budgets', table: 'ledger_budgets', order: 'budget_month.asc',
      toDb: function (b) { return { id: b.id, book_id: b.bookId || null, category_id: b.categoryId || null, budget_month: String(b.month || monthKeyOf(new Date())).slice(0, 7) + '-01', amount: Number(b.amount) || 0 }; },
      fromDb: function (r) { return { id: r.id, bookId: r.book_id || null, categoryId: r.category_id || null, month: String(r.budget_month || '').slice(0, 7), amount: Number(r.amount) || 0 }; } },
    { key: 'smsRules', table: 'ledger_sms_rules', order: 'priority.asc',
      toDb: function (r) { return { id: r.id, name: r.name || '', rule_type: r.ruleType === 'replace' ? 'replace' : 'exclude', match_mode: r.matchMode || 'contains', pattern: r.pattern, replacement: r.replacement == null ? '' : String(r.replacement), target_field: r.targetField || 'raw', priority: Number(r.priority) || 100, is_active: r.active !== false, note: txtOrNull(r.note) }; },
      fromDb: function (r) { return { id: r.id, name: r.name || '', ruleType: r.rule_type, matchMode: r.match_mode || 'contains', pattern: r.pattern, replacement: r.replacement || '', targetField: r.target_field || 'raw', priority: Number(r.priority) || 100, active: r.is_active !== false, note: r.note || '' }; } },
    { key: 'todos', table: 'ledger_todos', order: 'created_at.asc',
      toDb: function (t) { return { id: t.id, book_id: t.bookId || null, title: t.title, due_date: t.dueDate || null, priority: Number(t.priority) || 2, is_done: !!t.done, done_at: t.doneAt || null, tags: arrOf(t.tags), memo: txtOrNull(t.memo), created_at: t.createdAt || new Date().toISOString() }; },
      fromDb: function (r) { return { id: r.id, title: r.title, dueDate: r.due_date || null, priority: Number(r.priority) || 2, done: !!r.is_done, doneAt: r.done_at || null, bookId: r.book_id || null, tags: arrOf(r.tags), memo: r.memo || '', createdAt: r.created_at ? new Date(r.created_at).toISOString() : null }; } },
    { key: 'memos', table: 'ledger_memos', order: 'created_at.asc',
      toDb: function (m) { return { id: m.id, book_id: m.bookId || null, title: txtOrNull(m.title), body: m.body || '', is_pinned: !!m.pinned, tags: arrOf(m.tags), created_at: m.createdAt || new Date().toISOString() }; },
      fromDb: function (r) { return { id: r.id, title: r.title || '', body: r.body || '', pinned: !!r.is_pinned, bookId: r.book_id || null, tags: arrOf(r.tags), createdAt: r.created_at ? new Date(r.created_at).toISOString() : null, updatedAt: r.updated_at }; } },
    { key: 'transactions', table: 'ledger_transactions', order: 'txn_date.asc,txn_time.asc,created_at.asc',
      toDb: function (t) { var row = { id: t.id, book_id: t.bookId, txn_date: t.date, txn_time: t.time || null, kind: t.kind, amount: Number(t.amount) || 0, category_id: t.categoryId || null, asset_id: t.assetId || null, to_asset_id: t.toAssetId || null, card_id: t.cardId || null, merchant: txtOrNull(t.merchant), memo: txtOrNull(t.memo), tags: arrOf(t.tags), is_instant_settlement: !!t.instant, settlement_status: t.settlementStatus || 'none', settled_date: t.settledDate || null, recurring_rule_id: t.recurringRuleId || null, source: t.source || 'manual', ingest_hash: t.ingestHash || null, raw_sms: t.rawSms || null, import_batch_id: t.importBatchId || null, created_at: t.createdAt || new Date().toISOString() }; if (txExtraColsEnabled) { row.installment_label = t.installmentLabel || null; row.sub_currency = t.subCurrency || null; row.sub_rate = t.subRate == null ? null : t.subRate; row.sub_amount = t.subAmount == null ? null : t.subAmount; row.registrant = t.registrant || null; } return row; },
      fromDb: function (r) { return { id: r.id, bookId: r.book_id, date: r.txn_date, time: r.txn_time ? String(r.txn_time).slice(0, 5) : null, kind: r.kind, amount: Number(r.amount) || 0, categoryId: r.category_id || null, assetId: r.asset_id || null, toAssetId: r.to_asset_id || null, cardId: r.card_id || null, merchant: r.merchant || '', memo: r.memo || '', tags: arrOf(r.tags), instant: !!r.is_instant_settlement, settlementStatus: r.settlement_status || 'none', settledDate: r.settled_date || null, recurringRuleId: r.recurring_rule_id || null, source: r.source || 'manual', ingestHash: r.ingest_hash || null, rawSms: r.raw_sms || null, importBatchId: r.import_batch_id || null, createdAt: r.created_at ? new Date(r.created_at).toISOString() : null, createdBy: r.created_by || null, installmentLabel: r.installment_label || null, subCurrency: r.sub_currency || null, subRate: r.sub_rate == null ? null : Number(r.sub_rate), subAmount: r.sub_amount == null ? null : Number(r.sub_amount), registrant: r.registrant || null }; } }
  ];
  var TABLE_BY_KEY = {};
  TABLE_DEFS.forEach(function (d) { TABLE_BY_KEY[d.key] = d; });
  var WRITE_ORDER = ['books', 'categories', 'assets', 'cards', 'recurring', 'importBatches', 'budgets', 'smsRules', 'todos', 'memos', 'transactions'];
  var DELETE_ORDER = ['transactions', 'budgets', 'todos', 'memos', 'smsRules', 'importBatches', 'recurring', 'cards', 'assets', 'categories', 'books'];

  var SETTINGS_DEF = {
    toDb: function (s) {
      s = s || {};
      var tz = String(s.timezone || '').trim();
      var row = {
        id: 1, household_name: (s.householdName || '우리 가계부').slice(0, 60),
        month_start_day: Math.min(28, Math.max(1, Number(s.monthStartDay) || 1)),
        week_start_dow: Math.min(6, Math.max(0, Number(s.weekStartDow) || 0)),
        currency: /^[A-Z]{3}$/.test(String(s.currency || '')) ? s.currency : 'KRW',
        timezone: tz ? tz : 'Asia/Seoul'
      };
      if (settingsExtraEnabled) row.extra = (s.extra && typeof s.extra === 'object' && !Array.isArray(s.extra)) ? s.extra : {};
      return row;
    },
    fromDb: function (r) {
      r = r || {};
      var extra = (r.extra && typeof r.extra === 'object' && !Array.isArray(r.extra)) ? r.extra : {};
      return {
        householdName: r.household_name || '우리 가계부',
        monthStartDay: Number(r.month_start_day) || 1,
        weekStartDow: Number(r.week_start_dow) || 0,
        currency: r.currency || 'KRW',
        timezone: r.timezone || 'Asia/Seoul',
        subCurrency: extra.subCurrency || '',
        extra: extra
      };
    }
  };

  function snapshotStore(st) {
    st = st || store || {};
    var snap = { settings: SETTINGS_DEF.toDb(st.settings || {}) };
    TABLE_DEFS.forEach(function (def) {
      var map = {};
      (st[def.key] || []).forEach(function (it) { if (it && it.id) map[it.id] = def.toDb(it); });
      snap[def.key] = map;
    });
    // 깊은 복사로 스냅샷과 현재 store 간 객체 참조 공유를 막는다 (extra·tags 같은 중첩値を 뒤에서 mutate 해도 diff 가 잡히도록)
    return JSON.parse(JSON.stringify(snap));
  }

  function saveTokensFromAuth(data, fallbackEmail) {
    session = {
      mode: 'supabase',
      email: (data.user && data.user.email) || fallbackEmail || (session && session.email) || '',
      userId: (data.user && data.user.id) || (session && session.userId) || null,
      accessToken: data.access_token,
      refreshToken: data.refresh_token || (session && session.refreshToken) || null,
      expiresAt: data.expires_at || (Math.floor(Date.now() / 1000) + (Number(data.expires_in) || 3600)),
      obtainedAt: new Date().toISOString()
    };
    saveSession(session);
    // 토큰이 갱신되면 열려 있는 Realtime 채널에도 새 access_token 을 알려 준다
    try { realtimeSyncAccessToken(); } catch (e) { /* ignore */ }
  }

  var refreshPromise = null;
  function refreshSupabaseSession() {
    if (refreshPromise) return refreshPromise; // 동시 요청 시 갱신 1회만 수행
    refreshPromise = doRefreshSupabaseSession().then(function (s) { refreshPromise = null; return s; }, function (e) { refreshPromise = null; throw e; });
    return refreshPromise;
  }
  async function doRefreshSupabaseSession() {
    if (!session || !session.refreshToken) { var e1 = new Error('no refresh token'); e1.auth = true; throw e1; }
    var cfg = supaCfg();
    var res = await fetch(cfg.url + '/auth/v1/token?grant_type=refresh_token', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'apikey': cfg.key },
      body: JSON.stringify({ refresh_token: session.refreshToken })
    });
    if (!res.ok) { var e2 = new Error('refresh failed (HTTP ' + res.status + ')'); e2.auth = true; throw e2; }
    var data = await res.json().catch(function () { return null; });
    if (!data || !data.access_token) { var e3 = new Error('refresh returned no token'); e3.auth = true; throw e3; }
    saveTokensFromAuth(data, session.email);
    syncTokensToBackupSession();
    return session;
  }
  function syncTokensToBackupSession() {
    if (session && session.mode === 'supabase') saveSession(session);
  }

  function handleAuthExpired(msg) {
    clearSession();
    session = null;
    notifResetSession();
    lastSynced = null;
    SYNC_STATE.pending = false;
    SYNC_STATE.dirty = false;
    stopSyncTimers();
    try { closeModal(); } catch (e) { /* ignore */ }
    ui.screen = 'login';
    ui.loginTab = 'supabase';
    SYNC_STATE.loginNotice = msg || '세션이 만료되었습니다. 다시 로그인해 주세요.';
    renderLogin();
  }

  async function supaFetch(path, opts, retried) {
    opts = opts || {};
    if (isSupabaseSession() && session.expiresAt && (Math.floor(Date.now() / 1000) >= Number(session.expiresAt) - 30)) {
      try { await refreshSupabaseSession(); } catch (e) { handleAuthExpired('세션이 만료되었습니다. 다시 로그인해 주세요.'); var ea = new Error('auth expired'); ea.auth = true; throw ea; }
    }
    var cfg = supaCfg();
    var headers = {};
    Object.keys(opts.headers || {}).forEach(function (k) { headers[k] = opts.headers[k]; });
    headers['apikey'] = cfg.key;
    headers['Authorization'] = 'Bearer ' + (isSupabaseSession() ? session.accessToken : cfg.key);
    if (opts.body != null && !headers['Content-Type']) headers['Content-Type'] = 'application/json';
    var res = await fetch(cfg.url + path, { method: opts.method || 'GET', headers: headers, body: opts.body != null ? opts.body : undefined });
    if (res.status === 401 && !retried && isSupabaseSession() && session.refreshToken) {
      try { await refreshSupabaseSession(); } catch (e) { handleAuthExpired('세션이 만료되었습니다. 다시 로그인해 주세요.'); var e2 = new Error('auth expired'); e2.auth = true; throw e2; }
      return supaFetch(path, opts, true);
    }
    if (res.status === 401 && isSupabaseSession()) {
      handleAuthExpired('세션이 만료되었습니다. 다시 로그인해 주세요.');
      var e3 = new Error('auth expired'); e3.auth = true; throw e3;
    }
    return res;
  }

  async function supaJson(res, what) {
    if (!res.ok) {
      var body = null;
      try { body = await res.json(); } catch (e) { /* ignore */ }
      var msg = (body && (body.message || body.msg || body.error_description || body.error)) || ('HTTP ' + res.status);
      var err = new Error(msg);
      err.status = res.status;
      err.code = body && body.code;
      err.body = body;
      err.what = what || '';
      throw err;
    }
    if (res.status === 204) return null;
    var text = await res.text();
    if (!text) return null;
    try { return JSON.parse(text); } catch (e) { return null; }
  }

  async function supaSelectAll(table, order) {
    var out = [];
    var page = 1000;
    for (var offset = 0; offset < 100000; offset += page) {
      var q = '/rest/v1/' + table + '?select=*' + (order ? '&order=' + order : '') + '&limit=' + page + '&offset=' + offset;
      var res = await supaFetch(q);
      var rows = await supaJson(res, table);
      if (!Array.isArray(rows)) rows = rows ? [rows] : [];
      out = out.concat(rows);
      if (rows.length < page) break;
    }
    return out;
  }

  async function fetchStoreFromSupabase() {
    var reqKeys = ['settings', 'books', 'categories', 'assets', 'cards', 'recurring', 'importBatches', 'budgets', 'smsRules', 'todos', 'memos', 'transactions', 'members'];
    var reqs = {
      settings: supaSelectAll('ledger_settings', 'id.asc'),
      books: supaSelectAll('ledger_books', 'sort_order.asc'),
      categories: supaSelectAll('ledger_categories', 'sort_order.asc'),
      assets: supaSelectAll('ledger_assets', 'sort_order.asc'),
      cards: supaSelectAll('ledger_cards', 'sort_order.asc'),
      recurring: supaSelectAll('ledger_recurring_rules', 'day_of_month.asc'),
      importBatches: supaSelectAll('ledger_import_batches', 'created_at.desc'),
      budgets: supaSelectAll('ledger_budgets', 'budget_month.asc'),
      smsRules: supaSelectAll('ledger_sms_rules', 'priority.asc'),
      todos: supaSelectAll('ledger_todos', 'created_at.asc'),
      memos: supaSelectAll('ledger_memos', 'created_at.asc'),
      transactions: supaSelectAll('ledger_transactions', 'txn_date.asc,txn_time.asc,created_at.asc'),
      members: supaSelectAll('ledger_members', 'created_at.asc')
    };
    var results = await Promise.all(reqKeys.map(function (k) { return reqs[k]; }));
    var raw = {};
    reqKeys.forEach(function (k, i) { raw[k] = results[i] || []; });
    // 확장 컬럼(installment_label 등)이 실제 DB에 있는지 감지 (행이 있을 때 컬럼 키 존재 여부로 판단)
    if (raw.transactions.length) {
      txExtraColsEnabled = Object.prototype.hasOwnProperty.call(raw.transactions[0], 'installment_label');
    }
    var stSettings = raw.settings[0] ? SETTINGS_DEF.fromDb(raw.settings[0]) : defaultSettings();
    // ledger_settings.extra 컬럼 지원 여부 감지 (v1 DB 호환: 없으면 localStorage fallback 사용)
    settingsExtraEnabled = raw.settings.length ? Object.prototype.hasOwnProperty.call(raw.settings[0], 'extra') : true;
    var fbExtra = loadExtraFallback();
    if (fbExtra && typeof fbExtra === 'object' && !Array.isArray(fbExtra)) {
      var curEx = (stSettings.extra && typeof stSettings.extra === 'object') ? stSettings.extra : {};
      if (!settingsExtraEnabled) stSettings.extra = Object.assign({}, fbExtra, curEx);
      else if (Object.keys(curEx).length === 0) stSettings.extra = Object.assign({}, fbExtra);
    }
    if (!stSettings.extra || typeof stSettings.extra !== 'object') stSettings.extra = {};
    stSettings.subCurrency = stSettings.extra.subCurrency || stSettings.subCurrency || '';
    stSettings.timezone = stSettings.timezone || 'Asia/Seoul';
    var st = {
      version: 1,
      settings: stSettings,
      members: raw.members.map(function (r) { return { userId: r.user_id, displayName: r.display_name, role: r.role, isActive: r.is_active !== false }; }),
      books: raw.books.map(TABLE_BY_KEY.books.fromDb),
      categories: raw.categories.map(TABLE_BY_KEY.categories.fromDb),
      assets: raw.assets.map(TABLE_BY_KEY.assets.fromDb),
      // 카드 순서 편집(sort_order)이 서버 정렬과 상관없이 항상 같은 순서로 보이도록 로드 시 sortOrder 순 정렬
      cards: raw.cards.map(TABLE_BY_KEY.cards.fromDb).sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); }),
      recurring: raw.recurring.map(TABLE_BY_KEY.recurring.fromDb),
      importBatches: raw.importBatches.map(TABLE_BY_KEY.importBatches.fromDb),
      budgets: raw.budgets.map(TABLE_BY_KEY.budgets.fromDb),
      smsRules: raw.smsRules.map(TABLE_BY_KEY.smsRules.fromDb),
      todos: raw.todos.map(TABLE_BY_KEY.todos.fromDb),
      memos: raw.memos.map(TABLE_BY_KEY.memos.fromDb),
      transactions: raw.transactions.map(TABLE_BY_KEY.transactions.fromDb)
    };
    var ctMap = (stSettings.extra && stSettings.extra.cardText && typeof stSettings.extra.cardText === 'object') ? stSettings.extra.cardText : {};
    st.transactions.forEach(function (t) { if (ctMap[t.id]) t.cardText = ctMap[t.id]; });
    return st;
  }

  function sameMembers(a, b) { return JSON.stringify(a || []) === JSON.stringify(b || []); }

  async function loadFromSupabase() {
    var fresh = await fetchStoreFromSupabase();
    var changed = false;
    if (!store) { store = fresh; changed = true; }
    else {
      var changedRows = JSON.stringify(snapshotStore(store)) !== JSON.stringify(snapshotStore(fresh));
      var changedMembers = !sameMembers(store.members, fresh.members);
      if (changedRows || changedMembers) { store = fresh; changed = true; }
    }
    if (store && store.settings) saveExtraFallback(settingsExtra());
    lastSynced = snapshotStore(store);
    SYNC_STATE.lastSyncAt = Date.now();
    return changed;
  }

  function friendlyDbError(e) {
    var m = (e && e.message) || String(e);
    if (/duplicate key|unique/i.test(m)) return '이미 같은 값이 있습니다 (' + m.slice(0, 100) + ')';
    if (/row-level security|permission denied/i.test(m)) return '권한이 없습니다. ledger_members 등록을 확인해 주세요.';
    if (/check constraint|violates/i.test(m)) return '데이터 제약 조건에 맞지 않습니다 (' + m.slice(0, 120) + ')';
    if (/Failed to fetch|NetworkError|Load failed/i.test(m)) return '네트워크 연결을 확인해 주세요.';
    return m.slice(0, 140);
  }

  function diffSnapshots(base, target) {
    var upserts = {}, deletes = {};
    var settingsChanged = !base || JSON.stringify(base.settings) !== JSON.stringify(target.settings);
    TABLE_DEFS.forEach(function (def) {
      var b = (base && base[def.key]) || {};
      var t = target[def.key] || {};
      var up = [], del = [];
      Object.keys(t).forEach(function (id) { if (JSON.stringify(b[id]) !== JSON.stringify(t[id])) up.push(t[id]); });
      Object.keys(b).forEach(function (id) { if (!t[id]) del.push(id); });
      upserts[def.key] = up; deletes[def.key] = del;
    });
    return { settingsChanged: settingsChanged, upserts: upserts, deletes: deletes };
  }

  async function supaUpsertRows(table, rows, chunkSize) {
    chunkSize = chunkSize || 200;
    for (var i = 0; i < rows.length; i += chunkSize) {
      var chunk = rows.slice(i, i + chunkSize);
      var res = await supaFetch('/rest/v1/' + table + '?on_conflict=id', {
        method: 'POST',
        headers: { 'Prefer': 'resolution=merge-duplicates,return=minimal' },
        body: JSON.stringify(chunk)
      });
      if (!res.ok) {
        var body = null; try { body = await res.json(); } catch (e) { /* ignore */ }
        var err = new Error((body && (body.message || body.error || body.hint)) || ('HTTP ' + res.status));
        err.status = res.status; err.code = body && body.code; err.body = body; err.table = table;
        throw err;
      }
    }
  }
  async function supaDeleteIds(table, ids, chunkSize) {
    chunkSize = chunkSize || 80;
    for (var i = 0; i < ids.length; i += chunkSize) {
      var chunk = ids.slice(i, i + chunkSize);
      var res = await supaFetch('/rest/v1/' + table + '?id=in.(' + chunk.join(',') + ')', { method: 'DELETE' });
      if (!res.ok) {
        var body = null; try { body = await res.json(); } catch (e) { /* ignore */ }
        var err = new Error((body && (body.message || body.error)) || ('HTTP ' + res.status));
        err.status = res.status; err.code = body && body.code; err.table = table;
        throw err;
      }
    }
  }

  async function pushDiffToSupabase() {
    if (!isSupabaseSession()) return null;
    var target = snapshotStore(store);
    for (var attempt = 0; attempt < 2; attempt++) {
      var d = diffSnapshots(lastSynced, target);
      try {
        if (d.settingsChanged) await supaUpsertRows('ledger_settings', [target.settings], 1);
        for (var wi = 0; wi < WRITE_ORDER.length; wi++) {
          var def = TABLE_BY_KEY[WRITE_ORDER[wi]];
          var rows = d.upserts[def.key];
          if (rows && rows.length) await supaUpsertRows(def.table, rows, def.key === 'transactions' ? 150 : 200);
        }
        for (var di = 0; di < DELETE_ORDER.length; di++) {
          var ddef = TABLE_BY_KEY[DELETE_ORDER[di]];
          var ids = d.deletes[ddef.key];
          if (ids && ids.length) await supaDeleteIds(ddef.table, ids);
        }
        lastSynced = target;
        SYNC_STATE.lastSyncAt = Date.now();
        return d;
      } catch (e) {
        if (attempt === 0 && e) {
          var msg = String(e.message || '');
          var colMissing = /column|schema cache|could not find/i.test(msg);
          if (settingsExtraEnabled && /extra/i.test(msg) && colMissing) {
            settingsExtraEnabled = false;
            saveExtraFallback(settingsExtra());
            target = snapshotStore(store);
            continue;
          }
          if (txExtraColsEnabled && colMissing && /installment_label|sub_currency|sub_rate|sub_amount|registrant|column/i.test(msg)) {
            txExtraColsEnabled = false;
            target = snapshotStore(store);
            continue;
          }
        }
        throw e;
      }
    }
    return null;
  }

  var syncChain = Promise.resolve();
  function scheduleSupabaseSync() {
    if (!isSupabaseSession()) return syncChain;
    if (SYNC_STATE.inFlight) { SYNC_STATE.dirty = true; return syncChain; }
    SYNC_STATE.inFlight = true;
    SYNC_STATE.dirty = false;
    syncChain = syncChain.then(async function () {
      try {
        await pushDiffToSupabase();
      } catch (e) {
        if (e && e.auth) return;
        console.error('Supabase sync failed:', e);
        toast('DB 저장 오류: ' + friendlyDbError(e), 'err');
        try {
          await loadFromSupabase();
          if (ui.screen === 'app' && !isEditingNow()) renderApp();
        } catch (e2) { /* ignore */ }
      } finally {
        SYNC_STATE.inFlight = false;
        if (SYNC_STATE.dirty) setTimeout(function () { scheduleSupabaseSync(); }, 0);
        else if (SYNC_STATE.pending && !isEditingNow()) {
          SYNC_STATE.pending = false;
          setTimeout(function () { refreshFromSupabase({ reason: 'deferred' }); }, 60);
        }
      }
    });
    return syncChain;
  }

  function isModalOpen() { var r = byId('modalRoot'); return !!(r && r.innerHTML.trim() !== ''); }
  function isEditingNow() {
    var root = byId('modalRoot');
    if (root && root.innerHTML.trim() !== '') {
      // TODO·메모·알림 목록 시트는 입력 중이 아니면 실시간 공유를 위해 동기화를 막지 않는다
      if (!(root.querySelector('#todoSheet') || root.querySelector('#memoSheet') || root.querySelector('#notifSheet'))) return true;
      var ae0 = document.activeElement;
      var tg0 = ae0 ? String(ae0.tagName || '').toLowerCase() : '';
      if (tg0 === 'input' || tg0 === 'textarea' || tg0 === 'select') return true;
      return false;
    }
    var el = document.activeElement;
    if (!el) return false;
    var tag = String(el.tagName || '').toLowerCase();
    return tag === 'input' || tag === 'textarea' || tag === 'select';
  }

  async function refreshFromSupabase(opts) {
    opts = opts || {};
    if (ui.screen !== 'app') return false;
    if (!isSupabaseSession()) {
      // 데모 모드: localStorage 데모 상태 재조회 (현재 탭·가계부·날짜·검색어는 ui 에 그대로 유지)
      store = loadStore();
      notifAfterStoreChange();
      if (!isEditingNow() || opts.force) renderApp();
      SYNC_STATE.lastSyncAt = Date.now();
      triggerAutoPostRecurring(ui.month, 'refresh');
      return true;
    }
    if (SYNC_STATE.inFlight || SYNC_STATE.dirty) { SYNC_STATE.pending = true; return false; }
    if (!opts.force && isEditingNow()) { SYNC_STATE.pending = true; return false; }
    if (SYNC_STATE.refreshing) return false;
    SYNC_STATE.refreshing = true;
    try {
      var changed = await loadFromSupabase();
      if (changed) {
        notifAfterStoreChange();
        if (ui.bookId && !bookById(ui.bookId)) {
          var def0 = store.books.filter(function (b) { return b.isDefault; })[0] || store.books[0];
          ui.bookId = def0 ? def0.id : BOOK_SOEUN;
        }
        if (isEditingNow() && !opts.force) { SYNC_STATE.pending = true; }
        else {
          renderApp();
          // 열린 TODO·메모·알림 시트도 최신 데이터로 다시 그린다 (부부 실시간 공유)
          if (byId('todoSheet')) openTodoSheet();
          else if (byId('memoSheet')) openMemoSheet();
          else if (byId('notifSheet')) openNotifSheet();
        }
      }
      triggerAutoPostRecurring(ui.month, 'refresh');
      return changed;
    } catch (e) {
      if (e && e.auth) return false;
      console.error('Supabase refresh failed:', e);
      if (!opts.silent) toast('동기화 오류: ' + friendlyDbError(e), 'err');
      return false;
    } finally {
      SYNC_STATE.refreshing = false;
    }
  }

  function flushPendingSync() {
    if (!SYNC_STATE.pending) return;
    if (isEditingNow()) return;
    SYNC_STATE.pending = false;
    setTimeout(function () { refreshFromSupabase({ reason: 'deferred' }); }, 60);
  }

  // ---- Supabase Realtime(postgres_changes) WebSocket 클라이언트 ----
  // 별도 라이브러리 없이 Phoenix 프로토콜(vsn=1.0.0)을 직접 사용한다.
  //  * realtime:<channel> 토픽에 phx_join (config.postgres_changes: ledger_* 13종)
  //  * postgres_changes 이벤트가 오면 350ms debounce 로 refreshFromSupabase({ reason: 'realtime', silent: true })
  //  * 25초 heartbeat · phx_error/onclose 시 지수 백오프 재연결 · 로그아웃/세션만료 시 phx_leave + close
  function realtimeTopic() { return 'realtime:' + REALTIME.channel; }
  function realtimeNextRef() { REALTIME.refSeq += 1; return String(REALTIME.refSeq); }
  function realtimeSend(obj) {
    try {
      if (REALTIME.ws && REALTIME.ws.readyState === 1) { REALTIME.ws.send(JSON.stringify(obj)); return true; }
    } catch (e) { /* ignore */ }
    return false;
  }
  function realtimeWsUrl() {
    var cfg = supaCfg();
    var base = String(cfg.url || '').replace(/^https:/i, 'wss:').replace(/^http:/i, 'ws:').replace(/\/+$/, '');
    return base + '/realtime/v1/websocket?apikey=' + encodeURIComponent(cfg.key) + '&vsn=1.0.0';
  }
  function realtimeClearJoinTimer() {
    if (REALTIME.joinTimer) { clearTimeout(REALTIME.joinTimer); REALTIME.joinTimer = null; }
  }
  function realtimeStopHeartbeat() {
    if (REALTIME.heartbeatTimer) { clearInterval(REALTIME.heartbeatTimer); REALTIME.heartbeatTimer = null; }
    REALTIME.heartbeatPendingRef = null;
  }
  function realtimeStartHeartbeat() {
    realtimeStopHeartbeat();
    REALTIME.heartbeatTimer = setInterval(function () {
      if (!REALTIME.ws || REALTIME.ws.readyState !== 1) return;
      if (REALTIME.heartbeatPendingRef) {
        // 직전 heartbeat 응답이 없으면 끊긴 연결로 보고 닫는다(onclose → 재연결)
        try { REALTIME.ws.close(); } catch (e) { /* ignore */ }
        return;
      }
      var ref = realtimeNextRef();
      REALTIME.heartbeatPendingRef = ref;
      realtimeSend({ topic: 'phoenix', event: 'heartbeat', payload: {}, ref: ref });
    }, REALTIME_HEARTBEAT_MS);
  }
  function realtimeJoin(ws) {
    if (!ws || ws.readyState !== 1 || !isSupabaseSession()) return;
    var ref = realtimeNextRef();
    REALTIME.joinRef = ref;
    var changes = REALTIME_TABLES.map(function (t) { return { event: '*', schema: 'public', table: t }; });
    realtimeSend({
      topic: realtimeTopic(), event: 'phx_join',
      payload: {
        config: { broadcast: { ack: false, self: false }, presence: { key: '' }, postgres_changes: changes, private: false },
        access_token: session && session.accessToken ? session.accessToken : undefined
      },
      ref: ref, join_ref: ref
    });
    realtimeClearJoinTimer();
    REALTIME.joinTimer = setTimeout(function () {
      REALTIME.joinTimer = null;
      if (REALTIME.ws === ws && !REALTIME.joined) { try { ws.close(); } catch (e) { /* ignore */ } }
    }, REALTIME_JOIN_TIMEOUT_MS);
  }
  function realtimeSyncAccessToken() {
    if (!isSupabaseSession() || !REALTIME.ws || REALTIME.ws.readyState !== 1 || !REALTIME.joinRef) return;
    realtimeSend({
      topic: realtimeTopic(), event: 'access_token',
      payload: { access_token: session.accessToken }, ref: realtimeNextRef(), join_ref: REALTIME.joinRef
    });
  }
  function realtimeChangeTable(msg) {
    var p = msg && msg.payload;
    var d = (p && p.data) || p || {};
    var inner = (d && d.data) || {};
    var table = String(d.table || inner.table || '').replace(/^public\./, '');
    var schema = d.schema || inner.schema || 'public';
    if (!table) {
      var m = /^realtime:public[.:]([a-z_]+)$/.exec(String((msg && msg.topic) || ''));
      if (m) { table = m[1]; schema = 'public'; }
    }
    if (!table || (schema && schema !== 'public')) return '';
    return REALTIME_TABLES.indexOf(table) >= 0 ? table : '';
  }
  function realtimeScheduleRefresh() {
    REALTIME.events += 1;
    REALTIME.lastEventAt = Date.now();
    if (REALTIME.debounceTimer) clearTimeout(REALTIME.debounceTimer);
    REALTIME.debounceTimer = setTimeout(function () {
      REALTIME.debounceTimer = null;
      if (ui.screen !== 'app' || !isSupabaseSession()) return;
      refreshFromSupabase({ reason: 'realtime', silent: true });
    }, REALTIME_DEBOUNCE_MS);
  }
  function realtimeHandleMessage(ws, raw) {
    if (ws !== REALTIME.ws) return;
    var msg = null;
    try { msg = typeof raw === 'string' ? JSON.parse(raw) : raw; } catch (e) { return; }
    if (!msg || typeof msg !== 'object') return;
    var ev = String(msg.event || '');
    if (ev === 'phx_reply' && REALTIME.heartbeatPendingRef && String(msg.ref) === String(REALTIME.heartbeatPendingRef)) {
      REALTIME.heartbeatPendingRef = null;
      return;
    }
    if (ev === 'phx_reply' && REALTIME.joinRef && String(msg.ref) === String(REALTIME.joinRef)) {
      var status = msg.payload && msg.payload.status;
      if (status === 'ok') {
        REALTIME.joined = true; REALTIME.status = 'joined'; REALTIME.reconnectAttempt = 0;
        realtimeClearJoinTimer();
      } else {
        // 구독 거부(예: supabase_realtime publication 미설정) → 30초 백업 폴링으로 폴백, 백오프 재시도
        REALTIME.joined = false; REALTIME.status = 'error';
        try { ws.close(); } catch (e) { /* ignore */ }
      }
      return;
    }
    if (ev === 'postgres_changes') {
      if (realtimeChangeTable(msg)) realtimeScheduleRefresh();
      return;
    }
    if (ev === 'phx_error' || ev === 'phx_close') {
      if (msg.topic === 'phoenix') return;
      REALTIME.joined = false;
      try { ws.close(); } catch (e) { /* ignore */ }
    }
  }
  function realtimeScheduleReconnect() {
    if (!isSupabaseSession() || ui.screen !== 'app') return;
    if (REALTIME.reconnectTimer) return;
    var attempt = REALTIME.reconnectAttempt++;
    var delay = Math.min(REALTIME_RECONNECT_MAX_MS, REALTIME_RECONNECT_BASE_MS * Math.pow(2, attempt));
    REALTIME.reconnectTimer = setTimeout(function () {
      REALTIME.reconnectTimer = null;
      if (!isSupabaseSession() || ui.screen !== 'app') return;
      if (document.visibilityState === 'hidden') return; // 복귀(visibilitychange) 시 재연결
      startRealtime();
    }, delay);
  }
  function realtimeHandleClose(ws) {
    if (ws !== REALTIME.ws) return;
    REALTIME.ws = null;
    REALTIME.joined = false;
    REALTIME.joinRef = null;
    realtimeClearJoinTimer();
    realtimeStopHeartbeat();
    if (!isSupabaseSession() || ui.screen !== 'app') { REALTIME.status = 'idle'; return; }
    REALTIME.status = 'reconnecting';
    realtimeScheduleReconnect();
  }
  function startRealtime() {
    if (!isSupabaseSession() || typeof WebSocket === 'undefined') return;
    // 중복 구독 방지: 연결 중이거나 열린 소켓이 있으면 새로 만들지 않는다
    if (REALTIME.ws && (REALTIME.ws.readyState === 0 || REALTIME.ws.readyState === 1)) {
      if (REALTIME.ws.readyState === 1 && !REALTIME.joined && !REALTIME.joinRef) realtimeJoin(REALTIME.ws);
      return;
    }
    if (REALTIME.reconnectTimer) { clearTimeout(REALTIME.reconnectTimer); REALTIME.reconnectTimer = null; }
    var gen = ++REALTIME.generation;
    var ws;
    try { ws = new WebSocket(realtimeWsUrl()); }
    catch (e) { REALTIME.status = 'error'; realtimeScheduleReconnect(); return; }
    REALTIME.ws = ws;
    REALTIME.joined = false;
    REALTIME.joinRef = null;
    REALTIME.status = 'connecting';
    ws.onopen = function () {
      if (gen !== REALTIME.generation) return;
      realtimeJoin(ws);
      realtimeStartHeartbeat();
    };
    ws.onmessage = function (ev) {
      if (gen !== REALTIME.generation) return;
      realtimeHandleMessage(ws, ev && ev.data);
    };
    ws.onerror = function () { /* onclose 가 정리·재연결을 맡는다 */ };
    ws.onclose = function () {
      if (gen !== REALTIME.generation) return;
      realtimeHandleClose(ws);
    };
  }
  function stopRealtime() {
    REALTIME.generation += 1;
    if (REALTIME.debounceTimer) { clearTimeout(REALTIME.debounceTimer); REALTIME.debounceTimer = null; }
    if (REALTIME.reconnectTimer) { clearTimeout(REALTIME.reconnectTimer); REALTIME.reconnectTimer = null; }
    realtimeClearJoinTimer();
    realtimeStopHeartbeat();
    var ws = REALTIME.ws;
    var joinRef = REALTIME.joinRef;
    REALTIME.ws = null;
    REALTIME.joined = false;
    REALTIME.joinRef = null;
    REALTIME.reconnectAttempt = 0;
    REALTIME.status = 'idle';
    if (ws) {
      try {
        if (ws.readyState === 1 && joinRef) {
          ws.send(JSON.stringify({ topic: realtimeTopic(), event: 'phx_leave', payload: {}, ref: realtimeNextRef(), join_ref: joinRef }));
        }
      } catch (e) { /* ignore */ }
      ws.onopen = null; ws.onmessage = null; ws.onerror = null; ws.onclose = null;
      try { ws.close(); } catch (e) { /* ignore */ }
    }
  }

  function stopSyncTimers() {
    if (SYNC_STATE.timer) { clearInterval(SYNC_STATE.timer); SYNC_STATE.timer = null; }
    stopRealtime();
  }
  var lastFocusSync = 0;
  function triggerImmediateSync(force) {
    if (ui.screen !== 'app' || !isSupabaseSession()) return;
    if (document.visibilityState === 'hidden') return;
    // iOS Safari 백그라운드 복귀 등으로 끊긴 Realtime 연결은 즉시 복구한다
    if (!REALTIME.ws || (REALTIME.ws.readyState !== 0 && REALTIME.ws.readyState !== 1)) {
      if (REALTIME.reconnectTimer) { clearTimeout(REALTIME.reconnectTimer); REALTIME.reconnectTimer = null; }
      REALTIME.reconnectAttempt = 0;
      startRealtime();
    }
    var now = Date.now();
    if (!force && now - lastFocusSync < 400) return;
    lastFocusSync = now;
    refreshFromSupabase({ reason: force ? 'ptr' : 'focus', silent: true, force: !!force });
  }
  function startSyncTimers() {
    stopSyncTimers();
    if (!isSupabaseSession()) return;
    // 30초 백업 폴링 — Realtime 이벤트를 놓쳤거나 구독이 끊긴 경우를 보완한다
    SYNC_STATE.timer = setInterval(function () {
      if (ui.screen !== 'app' || !isSupabaseSession()) return;
      if (document.visibilityState === 'hidden') return;
      refreshFromSupabase({ reason: 'poll', silent: true });
    }, SYNC_POLL_MS);
    if (!SYNC_STATE.listenersBound) {
      SYNC_STATE.listenersBound = true;
      document.addEventListener('visibilitychange', function () {
        if (document.visibilityState === 'visible') triggerImmediateSync(false);
      });
      window.addEventListener('focus', function () { triggerImmediateSync(false); });
      window.addEventListener('online', function () { triggerImmediateSync(false); });
    }
    startRealtime();
  }

  // ---- iOS 전용 당겨서 새로고침(Pull-to-refresh) ---------------------------------
  var PTR = { enabled: false, tracking: false, dragging: false, startX: 0, startY: 0, dist: 0, threshold: 72, loading: false };
  function isIOSDevice() {
    var ua = navigator.userAgent || '';
    if (/iPhone|iPad|iPod/i.test(ua)) return true;
    // iPadOS 13+ (MacIntel + 터치)
    return navigator.platform === 'MacIntel' && Number(navigator.maxTouchPoints) > 1;
  }
  function ptrIndicator() { return byId('ptrIndicator'); }
  function ptrSetHeight(px, text, cls) {
    var el = ptrIndicator();
    if (!el) return;
    el.hidden = false;
    el.style.height = Math.max(0, Math.round(px)) + 'px';
    el.className = 'ptr-indicator' + (cls ? ' ' + cls : '');
    var t = el.querySelector('.ptr-text');
    if (t && text) t.textContent = text;
  }
  function ptrReset() {
    var el = ptrIndicator();
    if (!el) return;
    el.style.height = '0px';
    el.className = 'ptr-indicator';
    setTimeout(function () { if (!PTR.loading && el.style.height === '0px') el.hidden = true; }, 200);
  }
  function ptrBlocked() {
    if (ui.screen !== 'app') return true;
    if (isModalOpen()) return true;
    if (PTR.loading) return true;
    var sc = window.scrollY || (document.scrollingElement && document.scrollingElement.scrollTop) || document.documentElement.scrollTop || 0;
    return sc > 0;
  }
  function initPullToRefresh() {
    if (!isIOSDevice()) return; // 안드로이드·PC 브라우저에서는 전혀 동작하지 않는다
    PTR.enabled = true;
    document.addEventListener('touchstart', function (ev) {
      if (!PTR.enabled || ev.touches.length !== 1 || ptrBlocked()) { PTR.tracking = false; PTR.dragging = false; return; }
      // 가로 스와이프·가로 스크롤 영역(보고서 캐러셀·그래프·탭·달력 등)에서 시작한 터치는 PTR 이 가로채지 않는다.
      var tg = ev.target;
      if (tg && tg.closest && tg.closest('.rc-track, .rc-bar, .rc-chips, .rc-dots, .ct-chart-scroll, .cal-grid, .table-wrap, .preview-scroll, .tx-swipe-content')) {
        PTR.tracking = false; PTR.dragging = false; return;
      }
      PTR.tracking = true; PTR.dragging = false;
      PTR.startX = ev.touches[0].clientX; PTR.startY = ev.touches[0].clientY; PTR.dist = 0;
    }, { passive: true });
    document.addEventListener('touchmove', function (ev) {
      if (!PTR.tracking) return;
      if (ev.touches.length !== 1) { PTR.tracking = false; PTR.dragging = false; ptrReset(); return; }
      if (ptrBlocked()) { PTR.tracking = false; PTR.dragging = false; ptrReset(); return; }
      var dx = ev.touches[0].clientX - PTR.startX;
      var dy = ev.touches[0].clientY - PTR.startY;
      if (dy <= 0) { PTR.dist = 0; if (PTR.dragging) { PTR.dragging = false; } ptrReset(); return; }
      if (!PTR.dragging) {
        // 세로 아래 방향이 확실할 때만 PTR 시작 — 가로 스와이프(캐러셀 등)에는 양보하고 방향 확정 전엔 preventDefault 하지 않는다.
        if (Math.abs(dx) > Math.abs(dy)) { PTR.tracking = false; ptrReset(); return; }
        if (dy < 8) return;
        PTR.dragging = true;
      }
      if (ev.cancelable) ev.preventDefault();
      PTR.dist = Math.min(140, dy * 0.55);
      var ready = PTR.dist >= PTR.threshold;
      ptrSetHeight(PTR.dist, ready ? '놓으면 새로고침' : '당겨서 새로고침', 'dragging' + (ready ? ' ready' : ''));
    }, { passive: false });
    function finish() {
      if (!PTR.tracking) { PTR.dragging = false; return; }
      PTR.tracking = false;
      PTR.dragging = false;
      if (PTR.dist >= PTR.threshold) {
        PTR.loading = true;
        ptrSetHeight(PTR.threshold, '새로고침 중…', 'loading');
        Promise.resolve(refreshFromSupabase({ reason: 'ptr', force: true, silent: true })).then(function (changed) {
          PTR.loading = false;
          ptrReset();
          if (ui.screen === 'app') {
            renderApp();
            toast(changed ? '최신 데이터를 불러왔습니다' : '새로고침 완료', 'ok');
          }
        }, function () {
          PTR.loading = false; ptrReset();
        });
      } else {
        ptrReset();
      }
      PTR.dist = 0;
    }
    document.addEventListener('touchend', finish, { passive: true });
    document.addEventListener('touchcancel', function () { PTR.tracking = false; PTR.dragging = false; PTR.dist = 0; if (!PTR.loading) ptrReset(); }, { passive: true });
  }


  // ===========================================================================
  // 3. 조회 헬퍼
  // ===========================================================================
  function displayBookName(bookOrName) {
    var raw = (bookOrName && typeof bookOrName === 'object') ? bookOrName.name : bookOrName;
    var s = String(raw == null ? '' : raw).trim();
    if (!s) return '';
    return BOOK_DISPLAY_NAME[s] || s;
  }
  function isAllBooks(bookId) { return bookId === ALL_BOOK_ID; }
  function allBookVirtual() {
    return { id: ALL_BOOK_ID, name: ALL_BOOK_NAME, color: ALL_BOOK_COLOR, sortOrder: 0, isDefault: false, isVirtual: true, description: '4개 가계부 합산 보기' };
  }
  function realBooksSorted() {
    return (store && store.books ? store.books.slice() : []).sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); });
  }
  function switchBookList() { return [allBookVirtual()].concat(realBooksSorted()); }
  function bookTxnMatch(t, bookId) { return isAllBooks(bookId) || (t && t.bookId === bookId); }
  function resolveRealBookId(bookId, fallback) {
    var exists = function (id) { return !!(id && !isAllBooks(id) && store && store.books && store.books.some(function (b) { return b.id === id; })); };
    if (exists(bookId)) return bookId;
    if (exists(fallback)) return fallback;
    if (store && store.books && store.books.length) {
      var def = store.books.filter(function (b) { return b.isDefault; })[0] || store.books[0];
      if (def && def.id) return def.id;
    }
    return BOOK_SOEUN;
  }
  function loadUiBook() { try { return localStorage.getItem(LS_UI_BOOK) || ''; } catch (e) { return ''; } }
  function saveUiBook(id) { try { if (id) localStorage.setItem(LS_UI_BOOK, id); } catch (e) { /* ignore */ } }
  function bookById(id) {
    if (isAllBooks(id)) return allBookVirtual();
    return store.books.filter(function (b) { return b.id === id; })[0] || null;
  }
  function catById(id) { return store.categories.filter(function (c) { return c.id === id; })[0] || null; }
  // ---- 분류 정렬 헬퍼: 모든 화면(분류 관리·선택 팝업·각종 분류 선택/필터)이 같은 순서를 쓰도록 단일화 ----
  //   대분류 순서 = 그룹 내 최소 sortOrder → 이름, 소분류 순서 = sortOrder → 이름.
  //   sortOrder 가 0·900 처럼 서로 겹쳐도(같은 값) 순서 이동이 확실히 반영되도록 이동 시 전체를 10 간격 고유값으로 재정렬한다.
  function categorySortVal(c) { return Number(c && c.sortOrder) || 0; }
  function categorySortCmp(a, b) {
    return categorySortVal(a) - categorySortVal(b) || String((a && a.name) || '').localeCompare(String((b && b.name) || ''));
  }
  function categoryGroupsMap(list) {
    var byParent = {};
    (list || []).forEach(function (c) {
      if (!c || !c.parent) return;
      (byParent[c.parent] = byParent[c.parent] || []).push(c);
    });
    return byParent;
  }
  function categoryParentOrder(list) {
    var byParent = categoryGroupsMap(list);
    return Object.keys(byParent).sort(function (a, b) {
      var ma = Math.min.apply(null, byParent[a].map(categorySortVal));
      var mb = Math.min.apply(null, byParent[b].map(categorySortVal));
      return ma - mb || a.localeCompare(b);
    });
  }
  function categoryListInDisplayOrder(list) {
    var byParent = categoryGroupsMap(list);
    var out = [];
    categoryParentOrder(list).forEach(function (p) {
      byParent[p].slice().sort(categorySortCmp).forEach(function (c) { out.push(c); });
    });
    return out;
  }
  // 대분류 순서(parentOrder)대로, 각 대분류 안은 현재 표시 순서대로 전체 분류에 고유한 sortOrder(10,20,30…)를 다시 매긴다.
  function renumberCategoriesInOrder(parentOrder) {
    var byParent = categoryGroupsMap(store.categories);
    var ordered = [];
    (parentOrder || []).forEach(function (p) { if (byParent[p] && ordered.indexOf(p) < 0) ordered.push(p); });
    categoryParentOrder(store.categories).forEach(function (p) { if (ordered.indexOf(p) < 0) ordered.push(p); });
    var seq = 0;
    ordered.forEach(function (p) {
      byParent[p].slice().sort(categorySortCmp).forEach(function (c) {
        seq += 1;
        c.sortOrder = seq * 10;
      });
    });
  }
  // 새 소분류가 들어갈 sortOrder — 같은 대분류의 끝(최댓값+1), 새 대분류면 전체 맨 뒤(최댓값+10).
  function nextCategorySortOrder(parent) {
    var maxAll = store.categories.reduce(function (m, c) { return Math.max(m, categorySortVal(c)); }, 0);
    var sibs = store.categories.filter(function (c) { return c.parent === parent; });
    if (!sibs.length) return maxAll + 10;
    var sibMax = sibs.reduce(function (m, c) { return Math.max(m, categorySortVal(c)); }, 0);
    var val = sibMax + 1;
    var order = categoryParentOrder(store.categories);
    var pi = order.indexOf(parent);
    if (pi >= 0 && pi < order.length - 1) {
      var nextParent = order[pi + 1];
      var nextMin = Math.min.apply(null, store.categories.filter(function (c) { return c.parent === nextParent; }).map(categorySortVal));
      if (val >= nextMin) {
        renumberCategoriesInOrder(order);
        sibMax = store.categories.filter(function (c) { return c.parent === parent; }).reduce(function (m, c) { return Math.max(m, categorySortVal(c)); }, 0);
        val = sibMax + 1;
      }
    }
    return val;
  }
  // 배열(fullOrder)에서 key 를 otherKey 기준으로 dir(-1 위 / 1 아래) 방향으로 옮긴 새 순서를 돌려준다.
  function moveKeyInOrder(fullOrder, key, otherKey, dir) {
    var rest = fullOrder.filter(function (k) { return k !== key; });
    var oi = rest.indexOf(otherKey);
    if (oi < 0) return null;
    rest.splice(dir < 0 ? oi : oi + 1, 0, key);
    return rest;
  }
  // 대분류(그룹) 순서 이동 — visibleKeys(픽커의 현재 구분 필터 목록)가 있으면 그 안에서 이웃과 자리를 바꾼다.
  function moveCategoryGroup(parentKey, dir, visibleKeys) {
    if (!parentKey || !dir) return false;
    var order = categoryParentOrder(store.categories);
    if (order.indexOf(parentKey) < 0) return false;
    var vis = (visibleKeys || order).filter(function (k) { return order.indexOf(k) >= 0; });
    var vi = vis.indexOf(parentKey);
    var vj = vi + dir;
    if (vi < 0 || vj < 0 || vj >= vis.length) return false;
    var next = moveKeyInOrder(order, parentKey, vis[vj], dir);
    if (!next) return false;
    renumberCategoriesInOrder(next);
    persist();
    return true;
  }
  // 같은 대분류 안에서 소분류 순서 이동 — kindFilter 가 있으면 픽커에 보이는(활성·현재 구분) 항목끼리만 이웃을 판단한다.
  function moveCategoryItem(catId, dir, kindFilter) {
    if (!catId || !dir) return false;
    var c = catById(catId);
    if (!c) return false;
    var allSibs = store.categories.filter(function (x) { return x.parent === c.parent; });
    var fullIds = allSibs.slice().sort(categorySortCmp).map(function (x) { return x.id; });
    var vis = allSibs.filter(function (x) {
      if (kindFilter == null) return true;
      if (x.active === false) return false;
      var ek = catEffectiveKind(x);
      if (!kindFilter) return ek !== 'transfer';
      return ek === kindFilter || ek === 'both';
    }).sort(categorySortCmp).map(function (x) { return x.id; });
    var vi = vis.indexOf(catId);
    var vj = vi + dir;
    if (vi < 0 || vj < 0 || vj >= vis.length) return false;
    var next = moveKeyInOrder(fullIds, catId, vis[vj], dir);
    if (!next) return false;
    var rank = {};
    next.forEach(function (id, i) { rank[id] = i; });
    var parentOrder = categoryParentOrder(store.categories);
    var seq = 0;
    parentOrder.forEach(function (p) {
      var items = store.categories.filter(function (x) { return x.parent === p; });
      if (p === c.parent) items.sort(function (a, b) { return rank[a.id] - rank[b.id]; });
      else items.sort(categorySortCmp);
      items.forEach(function (x) { seq += 1; x.sortOrder = seq * 10; });
    });
    persist();
    return true;
  }
  function assetById(id) { return store.assets.filter(function (a) { return a.id === id; })[0] || null; }
  function cardById(id) { return store.cards.filter(function (c) { return c.id === id; })[0] || null; }
  function txnById(id) { return store.transactions.filter(function (t) { return t.id === id; })[0] || null; }

  function bookName(id) {
    if (isAllBooks(id)) return ALL_BOOK_NAME;
    var b = bookById(id);
    return b ? displayBookName(b) : '가계부';
  }
  function bookColor(id) {
    if (isAllBooks(id)) return ALL_BOOK_COLOR;
    var b = bookById(id);
    return b ? b.color : '#0f766e';
  }
  function catLabel(id) { var c = catById(id); return c ? c.parent + ' · ' + c.name : '분류 없음'; }
  function catEmoji(id) { var c = catById(id); return c ? (PARENT_EMOJI[c.parent] || '📌') : '📌'; }
  function txnTitle(t) { return t.merchant || (t.categoryId ? catLabel(t.categoryId) : (t.memo || KIND_LABEL[t.kind])); }

  // ===========================================================================
  // 3-B. 고정 금액 반복 규칙 — 매월 자동 반영 · 중복 방지 · 동시 실행 락
  //   - 로그인/데이터 로드/월·가계부 전환 시 auto_post && is_active 규칙 중
  //     반영일(말일 보정: 31일 → 2월 28/29일, 4·6·9·11월 30일)이 지난 해당 월 거래를 생성한다.
  //     미래 월은 자동 생성하지 않고, start_month · interval_months · end_month 주기를 지킨다.
  //   - 중복 방지: ① 같은 규칙·같은 월(recurring_rule_id) ② 같은 가계부·월·금액·정규화 가맹점(공백 제거·대소문자 무시)
  //   - DB 스키마 변경 없이 기존 ingest_hash unique 인덱스(recurring:<ruleId>:<YYYY-MM>)로
  //     다른 기기/탭의 동시 실행도 unique 충돌(409/23505) 시 최신 DB 재조회 후 중복 없이 수렴한다.
  // ===========================================================================
  var RECUR_LOCK = { busy: false, waiters: [] };
  var RECUR_INGEST_PREFIX = 'recurring:';
  var RECUR_WEB_LOCK_NAME = 'couple-household-recurring-post';

  function monthIndexOf(mk) {
    var p = String(mk == null ? '' : mk).slice(0, 7).split('-').map(Number);
    if (!p[0] || !p[1] || p[1] < 1 || p[1] > 12) return NaN;
    return p[0] * 12 + (p[1] - 1);
  }
  function normRecurKey(s) {
    // 공백 제거 + 대소문자 무시 비교 (예: "관리비 " = "관리비", "Netflix" = "netflix")
    return String(s == null ? '' : s).replace(/\s+/g, '').toLowerCase();
  }
  function recurringPostDate(mk, dayOfMonth) {
    var day = Math.min(Math.max(1, Math.round(Number(dayOfMonth) || 1)), daysInMonth(mk));
    return String(mk).slice(0, 7) + '-' + pad2(day);
  }
  // start_month · interval_months · end_month 주기에 해당 월이 포함되는가
  function recurringScheduleCoversMonth(rule, mk) {
    var mi = monthIndexOf(mk);
    if (!rule || isNaN(mi)) return false;
    var sm = rule.startMonth ? String(rule.startMonth).slice(0, 7) : '';
    if (sm) {
      var smi = monthIndexOf(sm);
      if (isNaN(smi) || mi < smi) return false;
      var interval = Math.max(1, Math.round(Number(rule.intervalMonths) || 1));
      if ((mi - smi) % interval !== 0) return false;
    }
    if (rule.endMonth) {
      var emi = monthIndexOf(String(rule.endMonth).slice(0, 7));
      if (!isNaN(emi) && mi > emi) return false;
    }
    return true;
  }
  // 자동 반영 조건: 활성 + auto_post + 주기 일치 + 미래 월 아님 + (이번 달이면) 오늘 >= 반영일(말일 보정)
  function recurringAutoDue(rule, mk, todayYmd) {
    if (!rule || rule.active === false || rule.autoPost !== true) return false;
    if (!recurringScheduleCoversMonth(rule, mk)) return false;
    var today = todayYmd || todayYMD();
    var mi = monthIndexOf(mk), ci = monthIndexOf(today.slice(0, 7));
    if (isNaN(mi) || isNaN(ci) || mi > ci) return false; // 미래 월은 자동 생성 안 함
    if (mi === ci && today < recurringPostDate(mk, rule.dayOfMonth)) return false; // 아직 반영일 전
    return true;
  }
  // 중복 판정: 'rule'(같은 규칙·같은 월 recurring_rule_id) · 'match'(같은 book·월·금액·정규화 merchant/title) · null
  function recurringDupReason(rule, mk) {
    if (!rule) return null;
    var month = String(mk).slice(0, 7);
    var titleKey = normRecurKey(rule.name);
    var amount = Math.round(Number(rule.amount) || 0);
    var list = (store && store.transactions) || [];
    for (var i = 0; i < list.length; i++) {
      var t = list[i];
      if (!t || String(t.date || '').slice(0, 7) !== month) continue;
      if (rule.id && t.recurringRuleId === rule.id) return 'rule';
      if (t.bookId !== rule.bookId) continue;
      if (Math.round(Number(t.amount) || 0) !== amount) continue;
      var txKey = normRecurKey(t.merchant || txnTitle(t));
      if (txKey && titleKey && txKey === titleKey) return 'match';
    }
    return null;
  }
  function buildRecurringTxn(rule, mk) {
    var month = String(mk).slice(0, 7);
    return {
      id: uid('tx'), bookId: rule.bookId, date: recurringPostDate(month, rule.dayOfMonth), time: '08:00',
      kind: rule.kind || 'expense', amount: Math.round(Number(rule.amount) || 0),
      categoryId: rule.categoryId || null, assetId: rule.assetId || null, toAssetId: rule.toAssetId || null,
      cardId: rule.cardId || null, merchant: rule.name, memo: rule.memo || '', tags: (rule.tags || []).slice(),
      instant: false, settlementStatus: 'none', settledDate: null,
      recurringRuleId: rule.id, source: 'recurring',
      ingestHash: RECUR_INGEST_PREFIX + rule.id + ':' + month,
      rawSms: null, importBatchId: null, createdAt: new Date().toISOString(), createdBy: notifLocalActor()
    };
  }
  // 같은 탭 동시 실행: promise 큐 락 / 같은 브라우저 다른 탭: Web Locks API(있으면)로 직렬화
  function withRecurringLock(fn) {
    return new Promise(function (resolve, reject) {
      var start = function () {
        RECUR_LOCK.busy = true;
        var p;
        try { p = Promise.resolve(fn()); } catch (e) { p = Promise.reject(e); }
        p.then(function (v) { resolve(v); }, function (e) { reject(e); }).then(function () {
          var next = RECUR_LOCK.waiters.shift();
          if (next) next(); else RECUR_LOCK.busy = false;
        });
      };
      if (RECUR_LOCK.busy) RECUR_LOCK.waiters.push(start); else start();
    });
  }
  function runWithRecurringLock(fn) {
    try {
      if (typeof navigator !== 'undefined' && navigator.locks && typeof navigator.locks.request === 'function') {
        return navigator.locks.request(RECUR_WEB_LOCK_NAME, function () { return withRecurringLock(fn); });
      }
    } catch (e) { /* Web Locks 미지원 → 같은 탭 큐 락만 사용 */ }
    return withRecurringLock(fn);
  }

  async function doRecurringPost(month, manual, opts) {
    opts = opts || {};
    month = String(month || '').slice(0, 7);
    if (!store || !month) return { posted: 0, skipped: 0, ignored: 0, rows: [], month: month };
    // 데모: 다른 탭이 localStorage 에 쓴 최신 내용을 반영(편집 중이 아닐 때만 호출됨)
    if (!isSupabaseSession() && opts.reloadDemo !== false) {
      try {
        var lsRaw = localStorage.getItem(LS_STORE);
        var parsed = lsRaw ? JSON.parse(lsRaw) : null;
        if (parsed && parsed.transactions && parsed.books && parsed.categories) store = parsed;
      } catch (e) { /* ignore */ }
    }
    var today = todayYMD();
    var picks = [];
    var skipped = 0, ignored = 0;
    (store.recurring || []).forEach(function (rule) {
      if (!rule || !rule.id) return;
      if (rule.active === false) { if (manual) ignored++; return; }
      if (!manual && rule.autoPost !== true) return;
      if (!recurringScheduleCoversMonth(rule, month)) { if (manual) ignored++; return; }
      if (!manual && !recurringAutoDue(rule, month, today)) return; // 반영일 전(이번 달) · 미래 월
      if (recurringDupReason(rule, month)) { skipped++; return; }
      picks.push(rule);
    });
    if (!picks.length) return { posted: 0, skipped: skipped, ignored: ignored, rows: [], month: month };

    var postedRows = [];
    if (!isSupabaseSession()) {
      postedRows = picks.map(function (rule) { return buildRecurringTxn(rule, month); });
      postedRows.forEach(function (t) { store.transactions.push(t); });
      persist();
    } else {
      // Supabase: 다른 기기/탭이 동시에 반영하면 ingest_hash unique 충돌(409/23505)이 난다.
      // → 최신 DB 를 다시 읽어 중복 규칙을 건너뛰고 남은 것만 재시도한다 (최대 4회).
      var remaining = picks.slice();
      var rounds = 0;
      while (remaining.length && rounds < 4) {
        rounds++;
        if (SYNC_STATE.inFlight || SYNC_STATE.dirty) { try { await syncChain; } catch (e0) { /* ignore */ } }
        var batchRows = remaining.map(function (rule) { return buildRecurringTxn(rule, month); });
        try {
          await supaUpsertRows('ledger_transactions', batchRows.map(function (t) { return TABLE_BY_KEY.transactions.toDb(t); }), 150);
          batchRows.forEach(function (t) { store.transactions.push(t); });
          postedRows = postedRows.concat(batchRows);
          lastSynced = snapshotStore(store);
          SYNC_STATE.lastSyncAt = Date.now();
          remaining = [];
        } catch (e) {
          var emsg = String((e && e.message) || e || '');
          var isDup = !!(e && (e.code === '23505' || e.status === 409)) || /duplicate key|unique constraint|23505/i.test(emsg);
          if (!isDup) throw e;
          try { await loadFromSupabase(); } catch (e2) { /* ignore */ }
          var beforeN = remaining.length;
          remaining = remaining.filter(function (rule) { return !recurringDupReason(rule, month); });
          var dropped = beforeN - remaining.length;
          skipped += dropped;
          if (!dropped) break; // 원인이 다르면 무한 재시도 방지
        }
      }
    }
    if (postedRows.length && ui.screen === 'app' && !isEditingNow()) renderApp();
    return { posted: postedRows.length, skipped: skipped, ignored: ignored, rows: postedRows, month: month };
  }

  // 수동 버튼 · 자동 트리거 공용 진입점 (직렬화 락 적용)
  function runRecurringPost(mk, opts) {
    opts = opts || {};
    var month = String(mk || (ui && ui.month) || monthKeyOf(new Date())).slice(0, 7);
    var manual = !!opts.manual;
    return runWithRecurringLock(function () { return doRecurringPost(month, manual, opts); });
  }

  // 자동 실행: 반영 대상이 없으면 아무 일도 하지 않는다(빠른 메모리 사전 검사).
  function autoPostRecurring(mk, reason) {
    if (!store || ui.screen !== 'app') return Promise.resolve(null);
    if (isEditingNow()) return Promise.resolve(null); // 입력 중에는 방해하지 않음(닫힌 뒤 refresh/전환에서 재시도)
    var month = String(mk || ui.month || monthKeyOf(new Date())).slice(0, 7);
    var today = todayYMD();
    var hasDue = (store.recurring || []).some(function (rule) {
      return recurringAutoDue(rule, month, today) && !recurringDupReason(rule, month);
    });
    if (!hasDue) return Promise.resolve({ posted: 0, skipped: 0, ignored: 0, rows: [], month: month });
    return runRecurringPost(month, { manual: false, reason: reason || 'auto' }).then(function (res) {
      if (res && res.posted > 0 && ui.screen === 'app' && !isEditingNow()) {
        toast('고정지출 ' + res.posted + '건을 ' + monthLabel(month) + '에 자동 반영했습니다' + (res.skipped ? ' · 이미 반영/중복 ' + res.skipped + '건 건너뜀' : ''), 'ok');
      }
      return res;
    }).catch(function (e) {
      if (e && e.auth) return null;
      console.error('Recurring auto-post failed:', e);
      return null;
    });
  }
  function triggerAutoPostRecurring(mk, reason) {
    try { return autoPostRecurring(mk, reason); } catch (e) { console.error('Recurring auto-post failed:', e); return Promise.resolve(null); }
  }

  function rangeForStartDay(mk, startDay) {
    var p = String(mk).split('-').map(Number);
    var y = p[0], m = p[1];
    var sd = Math.min(Math.max(Number(startDay) || 1, 1), 28);
    if (sd === 1) return { from: mk + '-01', to: ymd(new Date(y, m, 0)) };
    return { from: ymd(new Date(y, m - 1, sd)), to: ymd(new Date(y, m, sd - 1)) };
  }
  function periodRange(mk) { return rangeForStartDay(mk, store.settings.monthStartDay); }
  function weekStartOf(dateStr) {
    var d = parseYMD(dateStr);
    var diff = (d.getDay() - (Number(store.settings.weekStartDow) || 0) + 7) % 7;
    return ymd(addDays(d, -diff));
  }
  function txnsFor(bookId, from, to) {
    return store.transactions.filter(function (t) {
      return (isAllBooks(bookId) || bookId === 'all' || t.bookId === bookId) && t.date >= from && t.date <= to;
    });
  }
  function summarize(txns) {
    var income = 0, expense = 0, savings = 0;
    txns.forEach(function (t) {
      if (t.kind === 'income') income += t.amount;
      else if (t.kind === 'expense') expense += t.amount;
      else if (t.kind === 'transfer') savings += t.amount;
    });
    // 합계 = 수입 − 지출. 저축(kind='transfer')은 지출과 섞지 않고 savings 로 따로 합산한다.
    return { income: income, expense: expense, savings: savings, total: income - expense };
  }
  function assetBalance(a) {
    var b = a.initialBalance;
    store.transactions.forEach(function (t) {
      if (t.kind === 'income' && t.assetId === a.id) b += t.amount;
      else if (t.kind === 'expense' && t.assetId === a.id) b -= t.amount;
      else if (t.kind === 'transfer') {
        if (t.assetId === a.id) b -= t.amount;
        if (t.toAssetId === a.id) b += t.amount;
      }
    });
    return b;
  }
  function cardPerfRangeForMonth(card, mk) {
    var sd = Number(card.perfStartDay) || 1;
    if (sd === (Number(store.settings.monthStartDay) || 1)) return periodRange(mk);
    return rangeForStartDay(mk, sd);
  }
  function cardPerfRange(card) { return cardPerfRangeForMonth(card, ui.month); }
  function cardUsage(cardId, from, to) {
    var sum = 0;
    store.transactions.forEach(function (t) {
      if (t.kind === 'expense' && t.cardId === cardId && t.date >= from && t.date <= to) sum += t.amount;
    });
    return sum;
  }

  // ===========================================================================
  // 4. 토스트 · 모달
  // ===========================================================================
  // 토스트는 최대 2개만 유지하고, 같은 문구는 새 토스트로 교체한다(무한 누적·중복 방지)
  var TOAST_MAX = 2;
  var TOAST_DURATION_MS = 2800;
  function toast(msg, type) {
    var root = byId('toastRoot');
    if (!root) return;
    var text = String(msg == null ? '' : msg);
    Array.prototype.slice.call(root.children).forEach(function (el) {
      if (el.textContent === text) {
        if (el._toastTimer) clearTimeout(el._toastTimer);
        if (el.parentNode) el.parentNode.removeChild(el);
      }
    });
    while (root.children.length >= TOAST_MAX) {
      var first = root.firstElementChild;
      if (!first) break;
      if (first._toastTimer) clearTimeout(first._toastTimer);
      root.removeChild(first);
    }
    var d = document.createElement('div');
    d.className = 'toast' + (type ? ' ' + type : '');
    d.textContent = text;
    root.appendChild(d);
    d._toastTimer = setTimeout(function () { if (d.parentNode) d.parentNode.removeChild(d); }, TOAST_DURATION_MS);
  }
  function openModal(html) {
    txPicker = null;
    byId('modalRoot').innerHTML = html;
    document.documentElement.style.overflow = 'hidden';
  }
  function closeModal() {
    if (byId('txEntry')) txEntry = null;
    txPicker = null;
    txEditCalc = null;
    recCalc = null;
    byId('modalRoot').innerHTML = '';
    document.documentElement.style.overflow = '';
    pendingConfirm = null;
    flushPendingSync();
  }
  // 사용자가 닫기(✕ · 배경 · 취소 · pull-to-close)로 닫을 때: 분류 내역 팝업에서 넘어온
  // 내역 수정/확인 팝업이면 목록 팝업으로 되돌아가고, 목록 팝업 자체를 닫으면 상태를 비운다.
  function userCloseModal() {
    var root = byId('modalRoot');
    if (root && root.querySelector('#memoEditor')) { closeMemoEditor(); return; }
    if (root && root.querySelector('#catDrillModal')) { ui.catDrill = null; closeModal(); return; }
    if (root && root.querySelector('#settleDrillModal')) { ui.settleDrill = null; closeModal(); return; }
    if (ui.catDrill) { if (reopenCatDrillIfAny()) return; ui.catDrill = null; }
    if (ui.settleDrill) { if (reopenSettleDrillIfAny()) return; ui.settleDrill = null; }
    closeModal();
  }
  function modalHead(title) {
    return '<div class="modal-head"><h2>' + esc(title) + '</h2><button class="modal-close" type="button" data-action="modal-close" aria-label="닫기">✕</button></div>';
  }
  function confirmDialog(title, messageHtml, okLabel, onOk, danger) {
    pendingConfirm = onOk;
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead(title) +
        '<p class="ink2 small" style="line-height:1.65">' + messageHtml + '</p>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button>' +
        '<button type="button" class="btn ' + (danger ? 'danger' : 'primary') + '" data-action="confirm-ok">' + esc(okLabel || '확인') + '</button></div>' +
      '</div></div>'
    );
  }
  function showFormError(form, msg) {
    var box = form.querySelector('.form-error');
    if (box) { box.textContent = msg; box.classList.remove('hide'); }
    else { toast(msg, 'err'); }
  }
  function optionsHtml(items, selected, placeholder) {
    var h = placeholder != null ? '<option value="">' + esc(placeholder) + '</option>' : '';
    items.forEach(function (it) {
      var val = String(it[0]);
      var sel = (selected != null && String(selected) === val) ? ' selected' : '';
      h += '<option value="' + esc(val) + '"' + sel + '>' + esc(it[1]) + '</option>';
    });
    return h;
  }

  // ===========================================================================
  // 5. 로그인 화면 (Supabase 실제 DB 로그인 + 분리된 데모 샌드박스)
  // ===========================================================================
  function loginLogoHtml() {
    return '<img class="login-logo" src="icons/apple-touch-icon.png?v=2" alt="우리 가계부" width="64" height="64">';
  }
  function loginLoadingHtml() {
    return '<div class="login-wrap"><div class="login-card">' + loginLogoHtml() +
      '<h1>우리 가계부</h1><p class="login-loading">불러오는 중…</p></div></div>';
  }
  function renderLogin() {
    var root = byId('loginRoot');
    var cfg = loadSupaCfg();
    var saved = loadSession();
    var hasSavedTokens = !!(saved && saved.mode === 'supabase' && saved.email && saved.accessToken);
    root.innerHTML =
      '<div class="login-wrap"><div class="login-card">' +
        loginLogoHtml() +
        '<h1>우리 가계부</h1>' +
        '<div class="login-alerts">' +
          (SYNC_STATE.loginNotice ? '<div class="alert warn mb12">' + esc(SYNC_STATE.loginNotice) + '</div>' : '') +
          (hasSavedTokens
            ? '<div class="alert ok mb12">이전 로그인 세션: <b>' + esc(saved.email) + '</b><div class="mt8"><button type="button" class="btn sm primary" data-action="continue-session">이 세션으로 계속</button> <button type="button" class="btn sm" data-action="logout">로그아웃</button></div></div>'
            : '') +
        '</div>' +
        '<form data-form="supabase-login" class="login-form" autocomplete="on">' +
          '<div class="field"><label for="suEmail">이메일</label><input class="input" id="suEmail" name="email" type="email" inputmode="email" placeholder="이메일" autocomplete="email" autocapitalize="none" autocorrect="off" spellcheck="false" required></div>' +
          '<div class="field"><label for="suPw">비밀번호</label><input class="input" id="suPw" name="password" type="password" placeholder="비밀번호" autocomplete="current-password" required></div>' +
          '<div id="supaStatus" class="alert info hide"></div>' +
          '<button type="submit" class="btn primary block login-submit">로그인</button>' +
          '<button type="button" class="btn ghost block login-magic" data-action="magic-link">매직링크 보내기</button>' +
          '<details class="login-adv">' +
            '<summary>고급 설정 (서버 연결 · 데모)</summary>' +
            '<div class="login-adv-body">' +
              '<div class="field"><label for="suUrl">Supabase Project URL</label><input class="input" id="suUrl" name="projectUrl" type="url" placeholder="https://<project-ref>.supabase.co" value="' + esc(cfg.projectUrl || DEFAULT_SUPA_URL) + '" required></div>' +
              '<div class="field"><label for="suKey">Publishable key (public)</label><input class="input" id="suKey" name="publishableKey" type="text" placeholder="sb_publishable_..." value="' + esc(cfg.publishableKey || cfg.anonKey || DEFAULT_SUPA_KEY) + '" required><span class="hint">공개 클라이언트 키(anon/publishable)만 입력합니다. service_role 키는 넣지 마세요.</span></div>' +
              '<p class="note">💡 평소에는 <b>이메일 + 비밀번호 로그인</b>을 사용하세요. 매직링크·이메일 인증은 Supabase 무료 플랜의 기본 메일 발송 한도 때문에 <b>email rate limit exceeded</b> 오류가 날 수 있습니다.</p>' +
              '<p class="note">로그인하면 부부가 함께 쓰는 <b>실제 Supabase DB(ledger_* 테이블)</b>를 읽고 쓰며, Realtime 실시간 반영 + 탭 복귀·포커스 시 즉시 동기화 + 30초 백업 동기화로 최신 상태를 유지합니다.</p>' +
              '<div class="login-adv-sep"></div>' +
              '<ul class="login-list">' +
                '<li><span>📒</span><span>가계부 4개(공용 · 고정 · 은호 · 소이)와 통합 보기 전환 · 상단 수입/지출/합계 요약</span></li>' +
                '<li><span>📅</span><span>달력 · 일일 내역 · 검색 · 자산 · 카드 실적/즉시결제 정산판 · 예산 · 통계 · 보고서</span></li>' +
                '<li><span>⚡</span><span>신규 내역 · TODO · 메모 빠른 입력, 문자 규칙 테스터, Excel 백업/복원</span></li>' +
              '</ul>' +
              '<button type="button" class="btn block" data-action="enter-demo">데모로 둘러보기</button>' +
              '<p class="note">데모 데이터는 이 브라우저의 localStorage 샌드박스에만 저장됩니다. 실제 Supabase DB와는 완전히 분리되어 있으며 아무것도 쓰지 않습니다.</p>' +
              '<p class="note login-repo">저장소: <b>couple-household</b> · https://dmsgh5634-cell.github.io/couple-household/</p>' +
            '</div>' +
          '</details>' +
        '</form>' +
      '</div></div>';
    byId('appRoot').hidden = true;
    root.hidden = false;
    document.title = '우리 가계부 · 로그인';
  }

  function setSupaStatus(msg, type) {
    var el = byId('supaStatus');
    if (!el) return;
    el.className = 'alert ' + (type || 'info');
    el.textContent = msg;
    el.classList.remove('hide');
  }
  function authErrorMessage(data, status) {
    var raw = (data && (data.error_description || data.msg || data.message || data.error || data.code)) || ('HTTP ' + status);
    var s = String(raw);
    if (/rate limit|rate_limit|limit exceeded/i.test(s)) {
      return '이메일 발송/요청 한도를 초과했습니다 (email rate limit exceeded). 잠시 후 이메일+비밀번호 로그인으로 시도해 주세요.';
    }
    if (/invalid login credentials|invalid_grant|invalid credentials/i.test(s)) return '이메일 또는 비밀번호가 올바르지 않습니다.';
    if (/email not confirmed/i.test(s)) return '이메일 인증이 필요합니다. Supabase 대시보드에서 계정 이메일을 확인해 주세요.';
    return s;
  }

  async function supabaseLogin(form) {
    var fd = new FormData(form);
    var cfg0 = loadSupaCfg();
    var url = String(fd.get('projectUrl') || cfg0.projectUrl || DEFAULT_SUPA_URL || '').trim().replace(/\/+$/, '');
    var key = String(fd.get('publishableKey') || fd.get('anonKey') || cfg0.publishableKey || cfg0.anonKey || DEFAULT_SUPA_KEY || '').trim();
    var email = String(fd.get('email') || '').trim();
    var password = String(fd.get('password') || '');
    if (!/^https:\/\//i.test(url)) { setSupaStatus('Project URL 은 https:// 로 시작해야 합니다.', 'err'); return; }
    if (!key || !email || !password) { setSupaStatus('URL · publishable key · 이메일 · 비밀번호를 모두 입력해 주세요.', 'err'); return; }
    saveSupaCfg({ projectUrl: url, publishableKey: key });
    setSupaStatus('로그인 중…', 'info');
    try {
      var res = await fetch(url + '/auth/v1/token?grant_type=password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'apikey': key, 'Authorization': 'Bearer ' + key },
        body: JSON.stringify({ email: email, password: password })
      });
      var data = await res.json().catch(function () { return {}; });
      if (!res.ok) {
        setSupaStatus('로그인 실패: ' + authErrorMessage(data, res.status), 'err');
        return;
      }
      SYNC_STATE.loginNotice = '';
      saveTokensFromAuth(data, email);
      setSupaStatus('로그인 성공 — Supabase 데이터를 불러오는 중…', 'ok');
      try {
        store = null;
        await loadFromSupabase();
      } catch (e) {
        if (e && e.auth) { handleAuthExpired('로그인 세션이 만료되었습니다. 다시 로그인해 주세요.'); return; }
        setSupaStatus('로그인은 됐지만 데이터를 불러오지 못했습니다: ' + friendlyDbError(e), 'err');
        return;
      }
      enterApp();
      startSyncTimers();
    } catch (err) {
      setSupaStatus('네트워크 오류: ' + (err && err.message ? err.message : err), 'err');
    }
  }

  async function supabaseMagicLink() {
    var urlEl = byId('suUrl'), keyEl = byId('suKey'), emailEl = byId('suEmail');
    if (!urlEl || !keyEl || !emailEl) return;
    var url = String(urlEl.value || '').trim().replace(/\/+$/, '');
    var key = String(keyEl.value || '').trim();
    var email = String(emailEl.value || '').trim();
    if (!/^https:\/\//i.test(url) || !key || !email) { setSupaStatus('URL · publishable key · 이메일을 먼저 입력해 주세요.', 'err'); return; }
    saveSupaCfg({ projectUrl: url, publishableKey: key });
    setSupaStatus('매직링크 요청 중…', 'info');
    try {
      var res = await fetch(url + '/auth/v1/otp', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'apikey': key, 'Authorization': 'Bearer ' + key },
        body: JSON.stringify({ email: email, create_user: false })
      });
      if (!res.ok) {
        var d = await res.json().catch(function () { return {}; });
        setSupaStatus('매직링크 실패: ' + authErrorMessage(d, res.status), 'err');
        return;
      }
      setSupaStatus('매직링크를 보냈습니다. 메일함에서 링크를 눌러 주세요. (무료 플랜 메일 한도에 유의하세요)', 'ok');
    } catch (err) {
      setSupaStatus('네트워크 오류: ' + (err && err.message ? err.message : err), 'err');
    }
  }

  function enterApp() {
    session = loadSession() || session;
    ui.screen = 'app';
    byId('loginRoot').hidden = true;
    byId('loginRoot').innerHTML = '';
    byId('appRoot').hidden = false;
    if (!store) store = isSupabaseSession() ? { version: 1, settings: { householdName: '우리 가계부', monthStartDay: 1, weekStartDow: 0, currency: 'KRW' }, books: [], categories: [], assets: [], cards: [], transactions: [], budgets: [], recurring: [], smsRules: [], todos: [], memos: [], importBatches: [], members: [] } : loadStore();
    var b = bookById(ui.bookId) ? bookById(ui.bookId) : (store.books.filter(function (x) { return x.isDefault; })[0] || store.books[0]);
    ui.bookId = b ? b.id : BOOK_SOEUN;
    notifResetSession();
    notifEnsureInit();
    renderApp();
    window.scrollTo(0, 0);
    triggerAutoPostRecurring(ui.month, 'enter');
  }

  function enterDemo() {
    saveSession({ mode: 'demo' });
    session = { mode: 'demo' };
    store = loadStore(); // 데모 샌드박스만 사용 (Supabase 데이터와 섮이지 않음)
    ui.screen = 'app';
    ui.loginTab = 'supabase';
    byId('loginRoot').hidden = true;
    byId('loginRoot').innerHTML = '';
    byId('appRoot').hidden = false;
    var b = bookById(ui.bookId) ? bookById(ui.bookId) : (store.books.filter(function (x) { return x.isDefault; })[0] || store.books[0]);
    ui.bookId = b ? b.id : BOOK_SOEUN;
    notifResetSession();
    notifEnsureInit();
    renderApp();
    window.scrollTo(0, 0);
    triggerAutoPostRecurring(ui.month, 'enter');
  }

  function logoutToLogin() {
    clearSession();
    session = null;
    notifResetSession();
    store = null;
    lastSynced = null;
    stopSyncTimers();
    ui.catDrill = null;
    ui.settleDrill = null;
    closeModal();
    ui.screen = 'login';
    ui.loginTab = 'supabase';
    SYNC_STATE.loginNotice = '';
    renderLogin();
  }

  // ===========================================================================
  // 6. 앱 셸 (사이드바 · 상단 · 하단 내비 · 요약)
  // ===========================================================================
  // 미니멀 선형(stroke) SVG 아이콘 — 사이드바·하단 탭 공용 (currentColor 상속)
  var UI_ICONS = {
    home: '<path d="M3.5 10.5 12 3.5l8.5 7"/><path d="M5.5 9.5V20h13V9.5"/><path d="M9.5 20v-5.5h5V20"/>',
    calendar: '<rect x="3.5" y="5" width="17" height="15.5" rx="2.8"/><path d="M3.5 9.5h17M8 3.2v3.4M16 3.2v3.4"/>',
    daily: '<path d="M8.5 6h11.5M8.5 12h11.5M8.5 18h11.5"/><path d="M4 6h.01M4 12h.01M4 18h.01"/>',
    stats: '<path d="M4 20h16"/><path d="M7.5 20v-6.5M12 20V6M16.5 20v-9.5"/>',
    report: '<path d="M6.5 3.5h7.5l4 4v13H6.5z"/><path d="M14 3.5v4h4M9.5 12h5.5M9.5 16h5.5"/>',
    assets: '<path d="M3.5 9.5 12 4l8.5 5.5"/><path d="M5.5 10v8M10 10v8M14 10v8M18.5 10v8"/><path d="M3.5 20.5h17"/>',
    cards: '<rect x="3" y="6" width="18" height="12.5" rx="2.8"/><path d="M3 10.5h18M6.5 15h3"/>',
    budgets: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.2"/><path d="M12 4V2.2M12 21.8V20M4 12H2.2M21.8 12H20"/>',
    todo: '<rect x="4" y="4" width="16" height="16" rx="3.2"/><path d="m8.5 12.2 2.4 2.4 4.8-5"/>',
    categories: '<path d="M3.5 7.8a2.2 2.2 0 0 1 2.2-2.2h3.8l2 2h7a2.2 2.2 0 0 1 2.2 2.2v7a2.2 2.2 0 0 1-2.2 2.2H5.7a2.2 2.2 0 0 1-2.2-2.2z"/>',
    tags: '<path d="M3.5 12.3V5.8a2.3 2.3 0 0 1 2.3-2.3h6.5l8 8-8 8z"/><circle cx="8.2" cy="8.2" r="1.4"/>',
    recurring: '<path d="M17 2.8 20.2 6 17 9.2"/><path d="M3.5 11V9a3 3 0 0 1 3-3h13.7"/><path d="M7 21.2 3.8 18 7 14.8"/><path d="M20.5 13v2a3 3 0 0 1-3 3H3.8"/>',
    sms: '<path d="M5.5 4.5h13a2.2 2.2 0 0 1 2.2 2.2v7.6a2.2 2.2 0 0 1-2.2 2.2h-7.8L6.2 19.6v-3.1h-.7a2.2 2.2 0 0 1-2.2-2.2V6.7a2.2 2.2 0 0 1 2.2-2.2z"/>',
    settings: '<path d="M4 7h8.5M17.5 7H20M4 17h2.5M11.5 17H20"/><circle cx="15" cy="7" r="2.4"/><circle cx="9" cy="17" r="2.4"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.6-3.6"/>',
    more: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    bell: '<path d="M6.2 16.5h11.6l-1.5-2.3v-4.4a4.3 4.3 0 0 0-8.6 0v4.4z"/><path d="M10.2 19.2a1.9 1.9 0 0 0 3.6 0"/><path d="M12 5.2V3.9"/>',
    book: '<path d="M5 3.8h9.5a3 3 0 0 1 3 3V20a3 3 0 0 0-3-3H5z"/><path d="M5 3.8a2 2 0 0 0-2 2V17a2 2 0 0 1 2-2h11.5"/>'
  };
  function svgIcon(name) {
    return '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">' + (UI_ICONS[name] || '') + '</svg>';
  }
  var NAV_GROUPS = [
    { title: '메인', items: [['calendar', 'calendar', '달력'], ['daily', 'daily', '일일 내역'], ['stats', 'stats', '통계'], ['tags', 'report', '보고서']] },
    { title: '자산과 계획', items: [['assets', 'assets', '자산'], ['cards', 'cards', '카드'], ['budgets', 'budgets', '예산']] }
  ];
  // PC 좌측 사이드바 — 자주 찾는 설정·관리 화면 바로가기
  var SIDE_SETTINGS = [
    ['categories', 'categories', '분류 관리', { tab: 'master', master: 'categories' }],
    ['tags', 'tags', '태그 관리', { tab: 'master', master: 'tags' }],
    ['assets_cards', 'cards', '자산·카드 관리', { tab: 'master', master: 'assets' }],
    ['recurring', 'recurring', '고정 금액 관리', { tab: 'recurring' }],
    ['sms', 'sms', '문자 자동화/테스터', { tab: 'sms' }],
    ['general', 'settings', '기준정보·데이터 상태', { tab: 'general' }]
  ];
  function sideSettingActive(opt) {
    if (!opt || ui.view !== 'settings') return false;
    if ((ui.settingsTab || '') !== opt.tab) return false;
    if (opt.master) {
      var mt = ui.masterTab || 'categories';
      if (opt.master === 'assets' && (mt === 'assets' || mt === 'cards')) return true;
      if (opt.master !== mt) return false;
    }
    return true;
  }

  function renderSidebar() {
    var h = '';
    h += '<div class="side-brand"><div class="logo">' + svgIcon('book') + '</div><div class="side-brand-txt"><div class="name">' + esc(store.settings.householdName || '우리 가계부') + '</div><div class="sub">부부 전용 가계부</div></div></div>';
    // 데스크탑 사이드 가계부 전환 탭 — 통합 · 공용 · 고정 · 은호 · 소이
    h += '<div class="side-books" role="tablist" aria-label="가계부 전환">';
    switchBookList().forEach(function (b) {
      h += '<button type="button" class="side-item' + (b.id === ui.bookId ? ' active' : '') + '" style="--book-color:' + esc(b.color || '#0f766e') + '" data-action="set-book" data-book="' + esc(b.id) + '"><span class="dot" style="background:' + esc(b.color || '#0f766e') + '"></span><span class="grow ellipsis">' + esc(displayBookName(b)) + '</span></button>';
    });
    h += '</div>';
    h += '<button type="button" class="btn primary side-add" id="sideQuickAdd" data-action="quick-tx"><span aria-hidden="true">＋</span> 내역 추가</button>';
    NAV_GROUPS.forEach(function (g) {
      h += '<div class="side-group"><div class="side-title">' + esc(g.title) + '</div>';
      g.items.forEach(function (it) {
        h += '<button type="button" class="side-item' + (ui.view === it[0] ? ' active' : '') + '" data-action="nav" data-view="' + it[0] + '"><span class="ic">' + svgIcon(it[1]) + '</span><span>' + esc(it[2]) + '</span></button>';
        if (it[0] === 'tags') {
          h += '<button type="button" class="side-item" data-action="side-todo-memo"><span class="ic">' + svgIcon('todo') + '</span><span>TODO·메모</span></button>';
        }
      });
      h += '</div>';
    });
    h += '<div class="side-group side-settings-group"><div class="side-title">설정 · 관리</div>';
    SIDE_SETTINGS.forEach(function (s) {
      var o = s[3] || {};
      h += '<button type="button" class="side-item side-setting-item' + (sideSettingActive(o) ? ' active' : '') + '" data-action="side-settings" data-tab="' + esc(o.tab || '') + '"' + (o.master ? ' data-master="' + esc(o.master) + '"' : '') + '><span class="ic">' + svgIcon(s[1]) + '</span><span>' + esc(s[2]) + '</span></button>';
    });
    h += '<button type="button" class="side-item' + (ui.view === 'search' ? ' active' : '') + '" data-action="nav" data-view="search"><span class="ic">' + svgIcon('search') + '</span><span>검색</span></button>';
    h += '</div>';
    h += '<div class="side-group"><div class="side-title">더보기</div>' +
      '<button type="button" class="side-item' + (ui.view === 'settings' && !(ui.settingsTab || '') ? ' active' : '') + '" data-action="nav" data-view="settings"><span class="ic">' + svgIcon('settings') + '</span><span>설정 · 더보기</span></button>' +
    '</div>';
    h += '<div class="side-foot">' +
      '<div class="side-mode">' + (isSupabaseSession() ? '🔐 Supabase 연동 중: ' + esc(session.email || '') + '<br>실시간 동기화 · ' + syncStatusLabel() : '🧪 데모 모드 · localStorage') + '</div>' +
      '<button type="button" class="btn sm" data-action="logout">로그아웃</button>' +
    '</div>';
    byId('sidebar').innerHTML = h;
  }

  function syncStatusLabel() {
    if (!SYNC_STATE.lastSyncAt) return '동기화 대기';
    var d = new Date(SYNC_STATE.lastSyncAt);
    return pad2(d.getHours()) + ':' + pad2(d.getMinutes()) + ':' + pad2(d.getSeconds()) + ' 동기화';
  }

  function renderTopbar() {
    var books = switchBookList();
    var h = '';
    h += '<div class="app-header">' +
      '<div class="book-tabs" role="tablist" aria-label="가계부 선택">' +
        books.map(function (b) {
          var active = b.id === ui.bookId;
          return '<button type="button" class="book-chip' + (b.isVirtual ? ' book-chip-all' : '') + (active ? ' active' : '') + '" role="tab" aria-selected="' + (active ? 'true' : 'false') + '" data-action="set-book" data-book="' + esc(b.id) + '" style="--book-color:' + esc(b.color || '#0f766e') + '">' +
            '<span class="dot" style="background:' + esc(b.color || '#0f766e') + '"></span><span class="ellipsis">' + esc(displayBookName(b)) + '</span></button>';
        }).join('') +
        '<select id="bookSelect" class="book-select-sr" data-header="book" aria-label="가계부 선택" tabindex="-1">' +
          books.map(function (b) { return '<option value="' + esc(b.id) + '"' + (b.id === ui.bookId ? ' selected' : '') + '>' + esc(displayBookName(b)) + '</option>'; }).join('') +
        '</select>' +
      '</div>' +
      '<div class="header-tools">' +
        '<button type="button" class="btn sm primary desktop-add" id="desktopQuickAdd" data-action="quick-tx">＋ 내역</button>' +
        notifBellHtml() +
        '<button type="button" class="icon-btn search-btn' + (ui.view === 'search' ? ' active' : '') + '" id="headerSearchBtn" data-action="search-open" aria-label="검색" title="검색">🔍</button>' +
      '</div>' +
    '</div>';
    if (isHomeGroupView()) {
      var range = periodRange(ui.month);
      h += '<div class="month-bar">' +
        '<div class="month-nav" role="group" aria-label="월 이동">' +
          '<button type="button" class="mn-btn" data-action="month-prev" aria-label="이전 달">‹</button>' +
          '<button type="button" class="mn-label" data-action="month-today" title="오늘로 이동">' + esc(shortMonthLabel(ui.month)) + '</button>' +
          '<button type="button" class="mn-btn" data-action="month-next" aria-label="다음 달">›</button>' +
        '</div>' +
        '<div class="period-note" id="periodNote" data-from="' + esc(range.from) + '" data-to="' + esc(range.to) + '">' + esc(rangeLabel(range)) + '</div>' +
      '</div>';
      h += '<div class="subtab-bar">' +
        '<div class="subtabs" role="tablist" aria-label="홈 서브 탭">' +
          HOME_TAB_VIEWS.map(function (v) {
            var label = { calendar: '달력', daily: '일일', assets: '자산', cards: '카드', budgets: '예산' }[v];
            return '<button type="button" class="subtab-btn' + (ui.view === v ? ' active' : '') + '" role="tab" data-action="nav" data-view="' + v + '">' + label + '</button>';
          }).join('') +
        '</div>' +
        '<div class="subtab-tools">' +
          '<button type="button" class="tool-btn" data-action="quick-todo">TODO</button>' +
          '<button type="button" class="tool-btn" data-action="quick-memo">메모</button>' +
        '</div>' +
      '</div>';
    }
    byId('topbar').innerHTML = h;
  }

  function renderBottomNav() {
    var v = ui.view;
    var homeActive = HOME_ACTIVE_VIEWS.indexOf(v) >= 0;
    var h = '';
    h += '<button type="button" class="bn-item' + (homeActive ? ' active' : '') + '" data-action="nav" data-view="calendar"><span class="ic">' + svgIcon('home') + '</span><span class="bn-lbl">홈</span></button>';
    h += '<button type="button" class="bn-item' + (v === 'stats' ? ' active' : '') + '" data-action="nav" data-view="stats"><span class="ic">' + svgIcon('stats') + '</span><span class="bn-lbl">통계</span></button>';
    h += '<div class="bn-center"><button type="button" class="bn-plus" id="navQuickAdd" data-action="quick-tx" aria-label="신규 내역 추가" title="신규 내역">＋</button></div>';
    h += '<button type="button" class="bn-item' + (v === 'tags' ? ' active' : '') + '" data-action="nav" data-view="tags"><span class="ic">' + svgIcon('report') + '</span><span class="bn-lbl">보고서</span></button>';
    h += '<button type="button" class="bn-item' + (v === 'settings' ? ' active' : '') + '" data-action="nav" data-view="settings"><span class="ic">' + svgIcon('more') + '</span><span class="bn-lbl">더보기</span></button>';
    byId('bottomNav').innerHTML = h;
  }

  function summaryItemHtml(key, label, value, cls, neg) {
    var txt = (neg && value < 0 ? '−' : '') + '₩ ' + fmtNum(Math.abs(value));
    return '<span class="sum-item sum-' + key + '" data-sum="' + key + '"><span class="sum-lbl">' + esc(label) + '</span><b class="num">' + esc(txt) + '</b></span>';
  }

  function renderSummary() {
    var bar = byId('summaryBar');
    if (!bar) return;
    if (!isHomeGroupView()) { bar.innerHTML = ''; bar.hidden = true; return; }
    bar.hidden = false;
    var range = periodRange(ui.month);
    var txns = txnsFor(ui.bookId, range.from, range.to);
    var s = summarize(txns);
    var o = summaryOpts();
    var total = s.total;
    var parts = [];
    if (o.income) parts.push(summaryItemHtml('income', '수입', s.income, 'inc'));
    if (o.expense) parts.push(summaryItemHtml('expense', '지출', s.expense, 'exp', true));
    if (o.savings) parts.push(summaryItemHtml('savings', '저축', s.savings, 'sav'));
    if (o.total) parts.push(summaryItemHtml('total', '합계', total, 'total', true));
    var items = parts.length ? parts.join('<span class="sum-sep" aria-hidden="true">·</span>') : '<span class="muted small">표시 항목을 선택하세요</span>';
    bar.innerHTML = '<div class="summary-line">' +
      '<div class="sum-items">' + items + '</div>' +
      '<button type="button" class="opt-btn" data-action="summary-opts" aria-label="표기옵션">표기옵션</button>' +
    '</div>' +
      (settleSummaryVisible() ? settleSummaryHtml() : '');
  }

  // ---- 은호·소이 개인 가계부: 선택한 월의 미정산 / 정산 완료 지출 합산 ----
  function isSettleLedgerBook(bookId) { return bookId === BOOK_EUNHO || bookId === BOOK_SOI; }
  function settleMonthStats(bookId, month) {
    var range = periodRange(month);
    var unsettled = { count: 0, total: 0 }, settled = { count: 0, total: 0 };
    store.transactions.forEach(function (t) {
      if (t.bookId !== bookId || t.kind !== 'expense') return;
      if (t.date < range.from || t.date > range.to) return;
      var amt = Number(t.amount) || 0;
      if (t.settlementStatus === 'settled') { settled.count += 1; settled.total += amt; }
      else { unsettled.count += 1; unsettled.total += amt; }
    });
    return { unsettled: unsettled, settled: settled };
  }
  function settleSummaryVisible() {
    return (ui.view === 'calendar' || ui.view === 'daily') && isSettleLedgerBook(ui.bookId);
  }
  function settleSummaryHtml() {
    var st = settleMonthStats(ui.bookId, ui.month);
    function pill(kind, label, d) {
      return '<button type="button" class="settle-pill ' + kind + '" id="settlePill-' + kind + '" data-action="settle-drill-open" data-filter="' + kind + '" data-count="' + d.count + '" data-total="' + d.total + '" aria-label="' + esc(monthLabel(ui.month) + ' ' + label + ' ' + d.count + '건 ' + fmtWon(d.total) + ' 모아보기') + '">' +
        '<span class="ss-lbl">' + esc(label) + '</span> ' +
        '<span class="ss-val">' + d.count + '건 · ' + fmtNum(d.total) + '원</span>' +
        '<span class="ss-chev" aria-hidden="true">›</span>' +
      '</button>';
    }
    return '<div class="settle-summary" id="settleSummary" data-month="' + esc(ui.month) + '" data-book="' + esc(ui.bookId) + '">' +
      pill('unsettled', '미정산', st.unsettled) +
      pill('settled', '정산 완료', st.settled) +
    '</div>';
  }
  function settleDrillRows(drill) {
    var range = periodRange(drill.month);
    var wantSettled = drill.filter === 'settled';
    return store.transactions.filter(function (t) {
      if (t.bookId !== drill.bookId || t.kind !== 'expense') return false;
      if (t.date < range.from || t.date > range.to) return false;
      return (t.settlementStatus === 'settled') === wantSettled;
    }).sort(function (a, b) {
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      var ta = a.time || '99:99', tb = b.time || '99:99';
      if (ta !== tb) return ta < tb ? 1 : -1;
      return String(b.createdAt || '').localeCompare(String(a.createdAt || ''));
    });
  }
  function settleDrillModalHtml(drill) {
    if (!drill || !isSettleLedgerBook(drill.bookId)) return '';
    var st = settleMonthStats(drill.bookId, drill.month);
    var wantSettled = drill.filter === 'settled';
    var rows = settleDrillRows(drill);
    var total = rows.reduce(function (sum, t) { return sum + (Number(t.amount) || 0); }, 0);
    var title = bookName(drill.bookId) + ' ' + (wantSettled ? '정산 완료' : '미정산');
    var h = '<div class="modal-backdrop cat-drill-backdrop" data-action="modal-close">' +
      '<div class="modal cat-drill-modal settle-drill-modal" id="settleDrillModal" role="dialog" aria-modal="true" aria-label="' + esc(title) + ' 내역" data-filter="' + (wantSettled ? 'settled' : 'unsettled') + '" data-month="' + esc(drill.month) + '" data-book="' + esc(drill.bookId) + '" data-drill-count="' + rows.length + '" data-drill-total="' + total + '">' +
        modalHead((wantSettled ? '✅ ' : '🧾 ') + title) +
        '<div class="tx-pull-hint"><span class="tph-ic">↓</span><span>아래로 당겨서 닫기</span></div>' +
        '<div class="cat-drill-summary">' +
          '<div class="cds-main"><span class="cds-count" id="settleDrillCount">' + rows.length + '건</span><span class="cds-total" id="settleDrillTotal">합계 ' + fmtWon(total) + '</span></div>' +
          '<span class="cds-meta" id="settleDrillMeta">' + esc(monthLabel(drill.month) + ' · ' + bookName(drill.bookId)) + '</span>' +
        '</div>' +
        '<div class="seg settle-drill-tabs" role="tablist" aria-label="정산 상태">' +
          '<button type="button" class="seg-btn' + (!wantSettled ? ' active' : '') + '" data-action="settle-drill-filter" data-filter="unsettled" role="tab" aria-selected="' + (!wantSettled ? 'true' : 'false') + '">미정산 ' + st.unsettled.count + '건</button>' +
          '<button type="button" class="seg-btn' + (wantSettled ? ' active' : '') + '" data-action="settle-drill-filter" data-filter="settled" role="tab" aria-selected="' + (wantSettled ? 'true' : 'false') + '">정산 완료 ' + st.settled.count + '건</button>' +
        '</div>' +
        '<div class="cat-drill-list tx-list settle-drill-list" id="settleDrillList">';
    if (!rows.length) h += '<div class="empty">' + (wantSettled ? '정산 완료된 지출이 없어요.' : '미정산 지출이 없어요.') + '</div>';
    else rows.forEach(function (t) { h += txItemHtml(t, { showDate: true, settle: true }); });
    h += '</div>';
    if (rows.length) h += '<p class="note mt8 cat-drill-note">정산을 누르면 바로 반영돼요. 내역을 탭하면 수정할 수 있어요.</p>';
    h += '</div></div>';
    return h;
  }
  function openSettleDrill(filter) {
    var next = { filter: filter === 'settled' ? 'settled' : 'unsettled', month: ui.month, bookId: ui.bookId };
    var html = settleDrillModalHtml(next);
    if (!html) return false;
    ui.settleDrill = next;
    openModal(html);
    return true;
  }
  function reopenSettleDrillIfAny() {
    if (!ui.settleDrill) return false;
    var html = settleDrillModalHtml(ui.settleDrill);
    if (!html) { ui.settleDrill = null; return false; }
    openModal(html);
    return true;
  }
  function refreshSettleDrillIfOpen() {
    if (!ui.settleDrill) return false;
    var cur = byId('settleDrillModal');
    if (!cur) return false;
    var st = cur.scrollTop;
    var html = settleDrillModalHtml(ui.settleDrill);
    if (!html) { ui.settleDrill = null; closeModal(); return false; }
    openModal(html);
    var nm = byId('settleDrillModal');
    if (nm) nm.scrollTop = st;
    return true;
  }
  function syncSettleCheckInModal(id, settled) {
    var root = byId('modalRoot');
    if (!root) return;
    var btns = root.querySelectorAll('.settle-check');
    for (var i = 0; i < btns.length; i++) {
      if (btns[i].getAttribute('data-id') === id) {
        btns[i].classList.toggle('on', settled);
        btns[i].setAttribute('aria-checked', settled ? 'true' : 'false');
      }
    }
  }

  function openSummaryOptions() {
    var o = summaryOpts();
    function sw(key, label, desc) {
      return '<button type="button" class="settings-row opt-row" data-action="summary-opt" data-opt="' + key + '" role="switch" aria-checked="' + (!!o[key]) + '">' +
        '<span class="sr-main"><span class="sr-title">' + esc(label) + '</span>' + (desc ? '<span class="sr-sub">' + esc(desc) + '</span>' : '') + '</span>' +
        '<span class="sr-actions"><span class="switch' + (o[key] ? ' on' : '') + '"></span></span></button>';
    }
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead('표기옵션') +
        '<div class="sheet-group-title">표시 항목</div>' +
        sw('income', '수입', '이번 달 수입 합계') +
        sw('expense', '지출', '이번 달 지출 합계') +
        sw('savings', '저축', '이번 달 저축(상조 · 청약 · 적금) 합계 — 지출과 따로 합산') +
        sw('total', '합계', '수입 − 지출') +
        '<p class="note mt8">요약 바에 표시할 항목을 선택합니다. 선택은 이 브라우저에 저장됩니다.</p>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="summary-opts-reset">기본값 복원</button><button type="button" class="btn primary" data-action="modal-close">완료</button></div>' +
      '</div></div>'
    );
  }

  function setMonth(mk) {
    ui.month = mk;
    ui.dayEdit = false;
    if (ui.selectedDate.slice(0, 7) !== mk) {
      ui.selectedDate = (mk === monthKeyOf(new Date())) ? todayYMD() : (mk + '-01');
    }
    ui.dailyDate = ui.selectedDate;
    renderApp();
    triggerAutoPostRecurring(mk, 'month');
  }

  function moveDayTxn(id, dir, ds) {
    if (!id || !ds) return;
    var list = orderedDayTxns(ds, store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId) && t.date === ds; }));
    var ids = list.map(function (t) { return t.id; });
    var idx = ids.indexOf(id);
    var next = idx + dir;
    if (idx < 0 || next < 0 || next >= ids.length) return;
    ids[idx] = ids[next]; ids[next] = id;
    var map = dayOrderMap();
    map[ds] = ids;
    saveSettingsExtra();
    persist();
    renderApp();
  }

  function toggleTxnSettle(id) {
    var t = txnById(id);
    if (!t) return;
    var next = t.settlementStatus === 'settled' ? 'unsettled' : 'settled';
    t.settlementStatus = next;
    t.settledDate = next === 'settled' ? todayYMD() : null;
    // DB 제약(ledger_transactions_settlement_flag_chk: status != none 이면 is_instant_settlement=true)을 맞춘다.
    // 화면에서는 즉시결제 관련 문구를 노출하지 않는다.
    if (!t.instant) t.instant = true;
    function applySettleUi() {
      renderApp();
      // 모아보기 팝업이 열려 있으면 목록·건수·합계를 즉시 다시 그린다(정산 체크한 행은 반대 탭으로 이동).
      // 수정 모달 등 다른 팝업이 위에 떠 있으면 그 안의 체크 표시만 맞춘다.
      if (refreshSettleDrillIfOpen()) return;
      syncSettleCheckInModal(t.id, next === 'settled');
    }
    if (isSupabaseSession()) {
      var patch = { settlement_status: t.settlementStatus, settled_date: t.settledDate, is_instant_settlement: true };
      applySettleUi();
      supaFetch('/rest/v1/ledger_transactions?id=eq.' + encodeURIComponent(t.id), { method: 'PATCH', headers: { 'Prefer': 'return=minimal' }, body: JSON.stringify(patch) })
        .then(function (res) {
          if (!res.ok) throw new Error('HTTP ' + res.status);
          if (lastSynced && lastSynced.transactions) lastSynced.transactions[t.id] = TABLE_BY_KEY.transactions.toDb(t);
          toast(next === 'settled' ? '정산 완료로 표시했습니다' : '정산을 취소했습니다', 'ok');
        })
        .catch(function (e) {
          if (e && e.auth) return;
          toast('정산 상태 저장 오류: ' + friendlyDbError(e), 'err');
          loadFromSupabase().then(function () { applySettleUi(); }).catch(function () {});
        });
    } else {
      persist();
      applySettleUi();
      toast(next === 'settled' ? '정산 완료로 표시했습니다' : '정산을 취소했습니다', 'ok');
    }
  }

  // ===========================================================================
  // 7. 거래 아이템 렌더 (공용)
  // ===========================================================================
  function txItemHtml(t, opts) {
    opts = opts || {};
    var c = catById(t.categoryId);
    var color = c ? (PALETTE[(c.sortOrder || 0) % PALETTE.length]) : '#8b918b';
    var amountCls = t.kind === 'income' ? 'inc' : t.kind === 'expense' ? 'exp' : 'sav';
    var sign = t.kind === 'income' ? '+' : t.kind === 'expense' ? '−' : '';
    var catName = c ? (c.parent + ' · ' + c.name) : (t.kind === 'transfer' ? '저축' : '분류 없음');
    var bookBadgeHtml = '';
    if (opts.showBook) {
      var bc = bookColor(t.bookId);
      bookBadgeHtml = '<span class="badge book-badge" data-book-id="' + esc(t.bookId) + '" style="color:' + bc + ';border-color:' + bc + ';background:' + bc + '14">' + esc(bookName(t.bookId)) + '</span>';
    }
    var meta = bookBadgeHtml + '<span class="badge cat-solid">' + esc(catName) + '</span>';
    (t.tags || []).forEach(function (tg) {
      var tc = tagColor(tg);
      meta += '<span class="badge tag-dash" style="color:' + tc + ';border-color:' + tc + ';background:' + tc + '12">#' + esc(tg) + '</span>';
    });
    if (t.kind === 'transfer') meta += '<span class="badge saving">저축</span>' + (c && c.name ? '' : '');
    // 출처(source: 문자·엑셀·고정 등) 배지는 내역 목록에 표시하지 않음 — DB의 source 값은 그대로 보존
    var extras = [];
    if (opts.showDate) extras.push(t.date + (t.time ? ' ' + t.time : ''));
    else if (t.time) extras.push(t.time);
    var cardObj = t.cardId ? cardById(t.cardId) : null;
    var pay = cardObj ? cardObj.name : (t.cardText || (t.assetId ? (assetById(t.assetId) ? assetById(t.assetId).name : '자산') : ''));
    if (t.kind === 'transfer' && t.toAssetId) pay += ' → ' + (assetById(t.toAssetId) ? assetById(t.toAssetId).name : '');
    if (pay) extras.push(pay);
    if (t.memo) extras.push(t.memo);
    if (extras.length) meta += '<span class="tx-extra">' + esc(extras.join(' · ')) + '</span>';
    var iconHtml = '<div class="tx-icon tx-ic-round" style="background:' + color + '1f;color:' + color + '">' + catEmoji(t.categoryId) + '</div>';
    var mainHtml = '<div class="tx-main">' +
        '<div class="tx-title">' + esc(txnTitle(t)) + '</div>' +
        '<div class="tx-meta">' + meta + '</div>' +
      '</div>';
    var selectingNow = !!(opts.selectable && ui.select && ui.select.on);
    var showSettle = !!opts.settle && !selectingNow && (t.bookId === BOOK_EUNHO || t.bookId === BOOK_SOI);
    var settled = t.settlementStatus === 'settled';
    var settleHtml = showSettle ? '<button type="button" class="settle-check' + (settled ? ' on' : '') + '" data-action="toggle-settle" data-id="' + esc(t.id) + '" role="checkbox" aria-checked="' + (settled ? 'true' : 'false') + '" aria-label="정산 완료"><span class="sc-box" aria-hidden="true">✓</span>정산</button>' : '';
    var rightHtml = '<div class="tx-right">' +
        '<div class="tx-amount ' + amountCls + '">' + sign + fmtWon(t.amount) + '</div>' +
        settleHtml +
        '<div class="tx-registrant">' + esc(registrantOf(t)) + '</div>' +
      '</div>';
    if (selectingNow) {
      var isSel = ui.select.ids.indexOf(t.id) >= 0;
      return '<div class="tx-item tx-compact tx-selectable' + (isSel ? ' sel' : '') + '" role="button" tabindex="0" data-action="select-toggle" data-id="' + esc(t.id) + '" aria-pressed="' + (isSel ? 'true' : 'false') + '" aria-label="' + esc(txnTitle(t)) + ' 선택">' +
        '<span class="tx-checkbox" aria-hidden="true">✓</span>' + iconHtml + mainHtml + rightHtml +
      '</div>';
    }
    var orderHtml = '';
    if (opts.editTools) {
      orderHtml = '<div class="tx-order-tools">' +
        '<button type="button" class="tx-order-btn" data-action="day-order-up" data-id="' + esc(t.id) + '" data-date="' + esc(t.date) + '" aria-label="위로 이동"' + (opts.canUp ? '' : ' disabled') + '>↑</button>' +
        '<button type="button" class="tx-order-btn" data-action="day-order-down" data-id="' + esc(t.id) + '" data-date="' + esc(t.date) + '" aria-label="아래로 이동"' + (opts.canDown ? '' : ' disabled') + '>↓</button>' +
      '</div>';
    }
    var cls = 'tx-item tx-compact' + (opts.cls ? ' ' + opts.cls : '');
    return '<div class="' + cls + '" role="button" tabindex="0" data-action="tx-edit" data-id="' + esc(t.id) + '" data-txn-id="' + esc(t.id) + '" aria-label="' + esc(txnTitle(t)) + ' 수정">' +
      iconHtml + mainHtml + rightHtml + orderHtml +
    '</div>';
  }
  function orderedDayTxns(ds, list) {
    var ord = dayOrderMap()[ds];
    if (!Array.isArray(ord) || !ord.length) return list.slice().sort(byTimeAsc);
    var idx = {};
    ord.forEach(function (id, i) { idx[id] = i; });
    return list.slice().sort(function (a, b) {
      var ia = Object.prototype.hasOwnProperty.call(idx, a.id) ? idx[a.id] : 9999;
      var ib = Object.prototype.hasOwnProperty.call(idx, b.id) ? idx[b.id] : 9999;
      if (ia !== ib) return ia - ib;
      return byTimeAsc(a, b);
    });
  }
  function swipeItemHtml(t, opts) {
    var inner = txItemHtml(t, Object.assign({}, opts || {}, { cls: 'tx-swipe-content' }));
    return '<div class="tx-swipe" data-txn-id="' + esc(t.id) + '">' +
      '<button type="button" class="tx-swipe-del" data-action="tx-delete" data-id="' + esc(t.id) + '" aria-label="삭제">삭제</button>' + inner + '</div>';
  }

  function dayStatsHtml(txns) {
    var s = summarize(txns);
    return '<div class="mini-stats">' +
      '<div class="mini-stat"><div class="l">수입</div><div class="v inc">' + fmtWon(s.income) + '</div></div>' +
      '<div class="mini-stat"><div class="l">지출</div><div class="v exp">' + fmtWon(s.expense) + '</div></div>' +
      '<div class="mini-stat mini-stat-sav"><div class="l">저축</div><div class="v sav">' + fmtWon(s.savings) + '</div></div>' +
      '<div class="mini-stat"><div class="l">합계</div><div class="v">' + fmtWon(s.total) + '</div></div>' +
    '</div>';
  }

  // ===========================================================================
  // 8. 뷰: 달력
  // ===========================================================================
  function resetSelection() { ui.select = { on: false, scope: 'day', ids: [] }; }
  function selectionOn(scope) { return !!(ui.select && ui.select.on && ui.select.scope === scope); }
  function bulkSelectedTxns() {
    var ids = (ui.select && ui.select.ids) ? ui.select.ids.slice() : [];
    var map = {};
    ids.forEach(function (id) { map[id] = true; });
    return store.transactions.filter(function (t) { return map[t.id]; });
  }
  function bulkTargetDateDefault(list) {
    var seen = {};
    list.forEach(function (t) { if (t.date) seen[t.date] = true; });
    var keys = Object.keys(seen);
    if (keys.length === 1) return keys[0];
    if (ui.selectedDate && seen[ui.selectedDate]) return ui.selectedDate;
    return todayYMD();
  }
  // 선택 내역 복사·복제 전용 새 거래 객체 — 금액·분류·태그·가맹점·메모·결제수단은 복사하고
  // 중복 방지 키(ingestHash·rawSms·importBatchId·recurringRuleId)는 비워 충돌을 막는다(source='manual').
  function copyTxnObject(src, opts) {
    opts = opts || {};
    var t = {
      id: uid(),
      bookId: opts.bookId || src.bookId,
      date: opts.date || src.date,
      time: src.time || null,
      kind: src.kind,
      amount: Number(src.amount) || 0,
      categoryId: src.categoryId || null,
      assetId: src.assetId || null,
      toAssetId: src.toAssetId || null,
      cardId: src.cardId || null,
      merchant: src.merchant || '',
      memo: src.memo || '',
      tags: (src.tags || []).slice(),
      instant: !!src.instant,
      settlementStatus: 'none',
      settledDate: null,
      recurringRuleId: null,
      source: 'manual',
      ingestHash: null,
      rawSms: null,
      importBatchId: null,
      createdAt: new Date().toISOString(),
      createdBy: notifLocalActor()
    };
    // 새 항목이므로 정산 상태는 미정산으로 시작한다(즉시결제·정산 체크 거래 모두)
    if (t.instant || (src.settlementStatus && src.settlementStatus !== 'none')) t.settlementStatus = 'unsettled';
    if (src.installmentLabel) t.installmentLabel = src.installmentLabel;
    if (src.subCurrency) t.subCurrency = src.subCurrency;
    if (src.subRate != null) t.subRate = src.subRate;
    if (src.subAmount != null) t.subAmount = src.subAmount;
    if (src.cardText) t.cardText = src.cardText;
    return t;
  }
  function bulkCopyMoveModalHtml(mode) {
    var isMove = mode === 'move';
    var n = ui.select.ids.length;
    var list = bulkSelectedTxns();
    var defBook = resolveRealBookId((list.length && list[0].bookId) || ui.bookId);
    var defDate = bulkTargetDateDefault(list);
    var note = isMove
      ? '선택한 ' + n + '건을 대상 가계부·날짜로 이동합니다. 가계부가 바뀌면 지금 보는 목록에서 빠집니다.'
      : '선택한 ' + n + '건을 새 항목으로 복사합니다. 원본은 그대로 남습니다.';
    return '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('선택 ' + n + '건 · ' + (isMove ? '이동' : '복사')) +
      '<form data-form="' + (isMove ? 'select-bulk-move' : 'select-bulk-copy') + '" class="stack" novalidate>' +
        '<div class="field"><label>대상 가계부</label><select class="select" name="bookId">' + bookOptionsHtml(defBook) + '</select></div>' +
        '<div class="field"><span class="lbl">대상 날짜</span>' +
          '<div class="bulk-date-opts">' +
            '<label class="bulk-date-opt"><input type="radio" name="dateMode" value="keep" checked><span>원래 날짜 유지</span></label>' +
            '<label class="bulk-date-opt"><input type="radio" name="dateMode" value="set"><span>지정 날짜로 변경</span></label>' +
          '</div>' +
          '<input type="date" class="input" name="dateInput" value="' + esc(defDate) + '" disabled aria-label="지정 날짜">' +
        '</div>' +
        '<p class="note">' + note + '</p>' +
        '<div class="form-error alert err hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">' + (isMove ? '이동' : '복사') + '</button></div>' +
      '</form></div></div>';
  }
  function selectBarHtml(scope) {
    if (!selectionOn(scope)) return '';
    var n = ui.select.ids.length;
    var dis = n ? '' : ' disabled';
    return '<div class="select-bar" id="selectBar">' +
      '<div class="row sb-head"><span class="sb-count">' + n + '건 선택</span>' +
        '<button type="button" class="btn xs" data-action="select-all" data-scope="' + esc(scope) + '">전체 선택</button>' +
        '<button type="button" class="btn xs" data-action="select-mode-off">선택 취소</button></div>' +
      '<div class="sb-grid">' +
        '<button type="button" class="btn xs" data-action="select-bulk-copy"' + dis + '>복사</button>' +
        '<button type="button" class="btn xs" data-action="select-bulk-dup"' + dis + '>복제</button>' +
        '<button type="button" class="btn xs" data-action="select-bulk-move"' + dis + '>이동</button>' +
        '<button type="button" class="btn xs" data-action="select-bulk-cat"' + dis + '>분류 일괄 변경</button>' +
        '<button type="button" class="btn xs" data-action="select-bulk-tag"' + dis + '>태그 일괄 변경</button>' +
        '<button type="button" class="btn xs danger" data-action="select-bulk-delete"' + dis + '>선택 삭제</button>' +
      '</div>' +
    '</div>';
  }

  function dayPanelHtml() {
    var ds = ui.selectedDate;
    var allMode = isAllBooks(ui.bookId);
    var rawTxns = store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId) && t.date === ds; });
    var txns = orderedDayTxns(ds, rawTxns);
    var s = summarize(txns);
    var selecting = selectionOn('day');
    var editing = !!ui.dayEdit && !selecting;
    var h = '<div class="day-head">' +
      '<div class="day-head-left">' +
        '<span class="day-dot" style="background:' + esc(bookColor(ui.bookId)) + '"></span>' +
        '<b class="day-title">' + esc(dateLabelKo(ds)) + '</b>' +
        (allMode ? '<span class="badge accent day-all-badge">통합</span>' : '') +
        '<span class="day-count">' + txns.length + '건</span>' +
        (txns.length ? '<span class="day-sums">' + (s.income > 0 ? '<span class="inc">+' + fmtNum(s.income) + '</span> ' : '') + (s.expense > 0 ? '<span class="exp">−' + fmtNum(s.expense) + '</span> ' : '') + (s.savings > 0 ? '<span class="sav">저축 ' + fmtNum(s.savings) + '</span>' : '') + '</span>' : '') +
      '</div>' +
      '<div class="day-tools">' +
        (txns.length ? '<button type="button" class="btn xs' + (selecting ? ' primary' : '') + '" data-action="select-mode" data-scope="day">' + (selecting ? '선택 중' : '선택') + '</button>' : '') +
        (txns.length && !selecting ? '<button type="button" class="btn xs' + (editing ? ' primary' : '') + '" data-action="day-edit-toggle" data-date="' + esc(ds) + '">' + (editing ? '편집 완료' : '편집') + '</button>' : '') +
        '<button type="button" class="btn xs primary day-add" data-action="tx-add-date" data-date="' + esc(ds) + '">＋ 추가</button>' +
      '</div>' +
    '</div>' +
    selectBarHtml('day');
    if (!txns.length) {
      h += '<div class="day-empty"><span class="day-empty-txt">내역이 없습니다 · +로 추가</span>' +
        '<button type="button" class="btn xs primary" data-action="tx-add-date" data-date="' + esc(ds) + '">＋ 내역 추가</button></div>';
    } else {
      if (editing) h += '<div class="day-edit-hint">↑ ↓ 로 순서를 바꾸세요 · 왼쪽으로 밀면 삭제 버튼</div>';
      if (selecting) {
        h += '<div class="tx-list">' + txns.map(function (t) { return txItemHtml(t, { selectable: true, showBook: allMode }); }).join('') + '</div>';
      } else {
        h += '<div class="tx-list' + (editing ? ' day-edit' : '') + '">' + txns.map(function (t, idx) {
          return swipeItemHtml(t, { settle: true, showBook: allMode, editTools: editing, canUp: idx > 0, canDown: idx < txns.length - 1 });
        }).join('') + '</div>';
      }
    }
    return h;
  }

  function calCellItemsHtml(list) {
    if (!list || !list.length) return '';
    // PC 큰 달력 셀 — 금액이 큰 주요 내역 2건 + 더 있는 건수 요약
    var items = list.slice().sort(function (a, b) { return Math.abs(b.amount) - Math.abs(a.amount); }).slice(0, 2);
    var more = list.length - items.length;
    var h = '<span class="cal-items" aria-hidden="true">';
    items.forEach(function (t) {
      var title = String(txnTitle(t) || '');
      if (title.length > 10) title = title.slice(0, 10) + '…';
      var itemKindCls = t.kind === 'income' ? ' inc' : (t.kind === 'transfer' ? ' sav' : '');
      h += '<span class="cal-item-line"><span class="ci-dot' + itemKindCls + '"></span>' +
        '<span class="ci-t' + itemKindCls + '">' + esc(title) + '</span></span>';
    });
    if (more > 0) h += '<span class="cal-item-more">+' + more + '건 더</span>';
    h += '</span>';
    return h;
  }

  function viewCalendar() {
    var mk = ui.month;
    var first = parseYMD(mk + '-01');
    var dowStart = Number(store.settings.weekStartDow) || 0;
    var offset = (first.getDay() - dowStart + 7) % 7;
    var gridStart = addDays(first, -offset);
    var cells = [];
    for (var i = 0; i < 42; i++) cells.push(ymd(addDays(gridStart, i)));
    // 마지막 주가 전부 다음 달이면 잘라내기
    while (cells.length > 35) {
      var lastWeek = cells.slice(-7);
      var anyInMonth = lastWeek.some(function (d) { return d.slice(0, 7) === mk; });
      if (anyInMonth) break;
      cells = cells.slice(0, -7);
    }

    var bookTxns = store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId); });
    var byDate = {};
    bookTxns.forEach(function (t) { (byDate[t.date] = byDate[t.date] || []).push(t); });

    var dows = '';
    for (var w = 0; w < 7; w++) {
      var dw = (dowStart + w) % 7;
      dows += '<div class="cal-dow' + (dw === 0 ? ' sun' : dw === 6 ? ' sat' : '') + '">' + WEEKDAYS[dw] + '</div>';
    }
    dows += '<div class="cal-dow cal-weekhead">주별 합계</div>';

    var grid = '';
    cells.forEach(function (ds, idx) {
      var list = byDate[ds] || [];
      var inc = 0, exp = 0, sav = 0;
      list.forEach(function (t) { if (t.kind === 'income') inc += t.amount; else if (t.kind === 'expense') exp += t.amount; else if (t.kind === 'transfer') sav += t.amount; });
      var cls = 'cal-cell';
      if (ds.slice(0, 7) !== mk) cls += ' out';
      if (ds === todayYMD()) cls += ' today';
      if (ds === ui.selectedDate) cls += ' sel';
      var dayNum = Number(ds.slice(8, 10));
      var dowNum = parseYMD(ds).getDay();
      var amts = '';
      if (inc > 0) { var incTxt = '+' + fmtShort(inc); amts += '<span class="cal-amt inc' + (incTxt.length >= 7 ? ' long' : '') + '">' + incTxt + '</span>'; }
      if (exp > 0) { var expTxt = fmtShort(exp); amts += '<span class="cal-amt exp' + (expTxt.length >= 7 ? ' long' : '') + '">' + expTxt + '</span>'; }
      // 저축(상조·청약·적금)은 지출(빨강)과 다른 저축 전용 색(.sav)으로 표기한다.
      if (sav > 0) { var savTxt = fmtShort(sav); amts += '<span class="cal-amt sav' + (savTxt.length >= 7 ? ' long' : '') + '">' + savTxt + '</span>'; }
      grid += '<button type="button" class="' + cls + '" data-action="cal-day" data-date="' + ds + '" data-dow="' + dowNum + '" data-income="' + inc + '" data-expense="' + exp + '" data-savings="' + sav + '" title="' + ds + '">' +
        '<span class="cal-day">' + dayNum + '</span>' + amts + calCellItemsHtml(list) + '</button>';
      if ((idx + 1) % 7 === 0) {
        var wkDays = cells.slice(idx - 6, idx + 1);
        var wkInc = 0, wkExp = 0, wkSav = 0;
        wkDays.forEach(function (dd) {
          (byDate[dd] || []).forEach(function (t) { if (t.kind === 'income') wkInc += t.amount; else if (t.kind === 'expense') wkExp += t.amount; else if (t.kind === 'transfer') wkSav += t.amount; });
        });
        var curWk = wkDays.indexOf(todayYMD()) >= 0;
        grid += '<div class="cal-weekcell' + (curWk ? ' cur' : '') + '" data-week-start="' + wkDays[0] + '" data-income="' + wkInc + '" data-expense="' + wkExp + '" data-savings="' + wkSav + '" data-total="' + (wkInc - wkExp) + '" title="' + wkDays[0] + ' ~ ' + wkDays[6] + ' 주간 합계">' +
          '<span class="wk-l">' + Number(wkDays[0].slice(5, 7)) + '/' + Number(wkDays[0].slice(8, 10)) + '~</span>' +
          (wkInc > 0 ? '<span class="wk-inc">+' + fmtShort(wkInc) + '</span>' : '') +
          (wkExp > 0 ? '<span class="wk-exp">−' + fmtShort(wkExp) + '</span>' : '') +
          (wkSav > 0 ? '<span class="wk-sav">저축 ' + fmtShort(wkSav) + '</span>' : '') +
          '<span class="wk-tot">합 ' + fmtShort(wkInc - wkExp) + '</span>' +
        '</div>';
      }
    });

    // 주간 합계 (선택 날짜가 속한 주) — 데스크탑 보조 패널
    var ws = weekStartOf(ui.selectedDate);
    var weekDays = [];
    for (var k = 0; k < 7; k++) weekDays.push(ymd(addDays(parseYMD(ws), k)));
    var weekTxns = bookTxns.filter(function (t) { return t.date >= weekDays[0] && t.date <= weekDays[6]; });
    var weekRows = weekDays.map(function (ds) {
      var list = byDate[ds] || [];
      var inc = 0, exp = 0, sav = 0;
      list.forEach(function (t) { if (t.kind === 'income') inc += t.amount; else if (t.kind === 'expense') exp += t.amount; else if (t.kind === 'transfer') sav += t.amount; });
      var txt = [];
      if (inc > 0) txt.push('+' + fmtShort(inc));
      if (exp > 0) txt.push('−' + fmtShort(exp));
      if (sav > 0) txt.push('저축 ' + fmtShort(sav));
      return '<li><button type="button" class="week-row' + (ds === ui.selectedDate ? ' sel' : '') + '" data-action="cal-day" data-date="' + ds + '">' +
        '<span class="wd">' + Number(ds.slice(5, 7)) + '/' + Number(ds.slice(8, 10)) + ' (' + weekdayLabel(ds) + ')' + (ds === todayYMD() ? ' <span class="badge accent">오늘</span>' : '') + '</span>' +
        '<span class="wa">' + (txt.length ? '<span class="inc">' + (inc > 0 ? '+' + fmtShort(inc) : '') + '</span> <span class="exp">' + (exp > 0 ? '−' + fmtShort(exp) : '') + '</span>' + (sav > 0 ? ' <span class="sav">저축 ' + fmtShort(sav) + '</span>' : '') : '<span class="muted">—</span>') + '</span>' +
      '</button></li>';
    }).join('');

    var h = '';
    var monthFull = String(mk).slice(0, 4) + '년 ' + Number(mk.slice(5, 7)) + '월';
    h += '<div class="cal-layout">';
    h += '<div class="card cal-card"><div class="cal-pc-head"><div class="cal-pc-title">' + esc(monthFull) + '</div><div class="cal-pc-sub">날짜를 클릭하면 오른쪽에 그 날의 상세 내역이 열립니다</div></div>' +
      '<div class="cal-grid cal-with-week">' + dows + grid + '</div></div>';
    h += '<div class="cal-sep" aria-hidden="true"><span class="cal-sep-dot"></span></div>';
    h += '<div class="card day-panel" id="dayPanel">' + dayPanelHtml() + '</div>';
    h += '<div class="side-col cal-side">';
    h += '<div class="card tight">' +
      '<div class="between mb8"><h3>주간 합계</h3><span class="note">' + esc(ws.slice(5).replace('-', '.')) + ' ~ ' + esc(weekDays[6].slice(5).replace('-', '.')) + '</span></div>' +
      dayStatsHtml(weekTxns) +
      '<ul class="week-list mt8">' + weekRows + '</ul>' +
    '</div>';
    h += todoMemoPanelHtml();
    h += '</div>';
    h += '</div>';
    return h;
  }

  function byTimeAsc(a, b) {
    var ta = a.time || '99:99', tb = b.time || '99:99';
    if (ta < tb) return -1;
    if (ta > tb) return 1;
    return 0;
  }

  function todoMemoPanelHtml() {
    var todos = store.todos.slice().sort(function (a, b) {
      if (a.done !== b.done) return a.done ? 1 : -1;
      return (a.dueDate || '9999') < (b.dueDate || '9999') ? -1 : 1;
    });
    var memos = sortedMemos();
    var h = '<div class="card tight" id="todoMemoCard">' +
      '<div class="between mb8"><h3>✅ 할 일 <span class="muted small">(' + todos.filter(function (t) { return !t.done; }).length + ')</span></h3><button type="button" class="btn xs" data-action="quick-todo">＋ TODO</button></div>';
    if (!todos.length) h += '<div class="empty">할 일이 없어요.</div>';
    else {
      h += '<div class="master-list">';
      todos.slice(0, 6).forEach(function (td) {
        h += '<div class="settings-row">' +
          '<div class="sr-main"><div class="sr-title" style="' + (td.done ? 'text-decoration:line-through;color:var(--muted)' : '') + '">' + (td.priority === 1 ? '🔴 ' : td.priority === 3 ? '⚪ ' : '') + esc(td.title) + '</div>' +
          '<div class="sr-sub">' + (td.dueDate ? '마감 ' + esc(td.dueDate) : '마감 없음') + (td.bookId ? ' · ' + esc(bookName(td.bookId)) : '') + '</div></div>' +
          '<div class="sr-actions"><button type="button" class="icon-btn" data-action="todo-toggle" data-id="' + esc(td.id) + '" title="완료 토글">' + (td.done ? '🔄' : '✅') + '</button>' +
          '<button type="button" class="icon-btn" data-action="todo-edit" data-id="' + esc(td.id) + '" title="수정">✏️</button>' +
          '<button type="button" class="icon-btn" data-action="todo-delete" data-id="' + esc(td.id) + '" title="삭제">🗑️</button></div>' +
        '</div>';
      });
      h += '</div>';
    }
    h += '<div class="divider"></div>' +
      '<div class="between mb8"><h3>📝 메모 <span class="muted small">(' + memos.length + ')</span></h3><button type="button" class="btn xs" data-action="quick-memo">＋ 메모</button></div>';
    if (!memos.length) h += '<div class="empty">메모가 없어요.</div>';
    else {
      h += '<div class="master-list">';
      memos.slice(0, 5).forEach(function (m) {
        h += '<div class="settings-row memo-panel-row" role="button" tabindex="0" data-action="memo-open" data-id="' + esc(m.id) + '">' +
          '<div class="sr-main"><div class="sr-title">' + (m.pinned ? '📌 ' : '') + esc(m.title || '(제목 없음)') + '</div><div class="sr-sub">' + esc((m.body || '').slice(0, 48)) + ((m.body || '').length > 48 ? '…' : '') + '</div></div>' +
          '<div class="sr-actions"><button type="button" class="icon-btn" data-action="memo-delete" data-id="' + esc(m.id) + '" title="삭제">🗑️</button></div>' +
        '</div>';
      });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  // ===========================================================================
  // 9. 뷰: 일일 내역
  // ===========================================================================
  function viewDaily() {
    var range = periodRange(ui.month);
    var allMode = isAllBooks(ui.bookId);
    var all = store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId) && t.date >= range.from && t.date <= range.to; });
    var byDate = {};
    all.forEach(function (t) { (byDate[t.date] = byDate[t.date] || []).push(t); });
    var dates = Object.keys(byDate).sort(function (a, b) { return a < b ? 1 : a > b ? -1 : 0; });
    var selecting = selectionOn('daily');
    var addDate = (ui.selectedDate >= range.from && ui.selectedDate <= range.to) ? ui.selectedDate
      : ((todayYMD() >= range.from && todayYMD() <= range.to) ? todayYMD() : range.from);
    var h = '';
    h += '<div class="card daily-head-card">' +
      '<div class="between wrap mb8">' +
        '<div class="row"><span class="dot" style="background:' + esc(bookColor(ui.bookId)) + '"></span><h3>📋 ' + esc(bookName(ui.bookId)) + ' · ' + esc(monthLabel(ui.month)) + ' 일일 내역</h3>' + (allMode ? '<span class="badge accent day-all-badge">4개 합산</span>' : '') + '</div>' +
        '<div class="row">' +
          (all.length ? '<button type="button" class="btn sm' + (selecting ? ' primary' : '') + '" data-action="select-mode" data-scope="daily">' + (selecting ? '선택 중' : '선택') + '</button>' : '') +
          '<button type="button" class="btn primary sm" data-action="tx-add-date" data-date="' + esc(addDate) + '">＋ 내역 추가</button>' +
        '</div>' +
      '</div>' +
      '<div class="row small muted mb8"><span>' + esc(rangeLabel(range)) + ' · ' + dates.length + '일 · ' + all.length + '건</span><span>·</span><span>최신순</span></div>' +
      '<div class="mt4">' + dayStatsHtml(all) + '</div>' +
    '</div>';
    h += selectBarHtml('daily');
    if (!dates.length) {
      h += '<div class="card"><div class="empty"><span class="big">📭</span>이 기간의 내역이 없어요.<br>“＋ 내역 추가”로 기록해 보세요.</div></div>';
      return h;
    }
    dates.forEach(function (ds) {
      var list = orderedDayTxns(ds, byDate[ds]);
      var s = summarize(list);
      h += '<div class="card daily-day-group" data-date="' + esc(ds) + '" data-count="' + list.length + '" data-income="' + s.income + '" data-expense="' + s.expense + '" data-savings="' + s.savings + '">' +
        '<div class="daily-day-head">' +
          '<div class="daily-day-title"><b>' + esc(dateLabelKo(ds)) + '</b>' + (ds === todayYMD() ? ' <span class="badge accent">오늘</span>' : '') + '</div>' +
          '<div class="daily-day-meta">' +
            '<span class="badge">' + list.length + '건</span>' +
            (s.income > 0 ? '<span class="daily-sum inc">수입 ' + fmtWon(s.income) + '</span>' : '') +
            (s.expense > 0 ? '<span class="daily-sum exp">지출 ' + fmtWon(s.expense) + '</span>' : '') +
            (s.savings > 0 ? '<span class="daily-sum sav">저축 ' + fmtWon(s.savings) + '</span>' : '') +
            (s.income === 0 && s.expense === 0 && s.savings === 0 ? '<span class="muted small">내역</span>' : '') +
          '</div>' +
        '</div>' +
        '<div class="tx-list">' + (selecting
          ? list.map(function (t) { return txItemHtml(t, { selectable: true, showBook: allMode }); }).join('')
          : list.map(function (t) { return swipeItemHtml(t, { settle: true, showBook: allMode }); }).join('')) + '</div>' +
      '</div>';
    });
    return h;
  }

  // ===========================================================================
  // 10. 뷰: 검색
  // ===========================================================================
  function tagCountsMap() {
    var map = {};
    store.transactions.forEach(function (t) { (t.tags || []).forEach(function (tg) { map[tg] = (map[tg] || 0) + 1; }); });
    return map;
  }
  function allTags() {
    var map = tagCountsMap();
    return Object.keys(map).sort(function (a, b) { return map[b] - map[a] || a.localeCompare(b); });
  }
  function allKnownTags() {
    var counts = tagCountsMap();
    var meta = tagMeta();
    var set = {};
    Object.keys(counts).forEach(function (tg) { set[tg] = true; });
    Object.keys(meta).forEach(function (tg) { if (tg) set[tg] = true; });
    return Object.keys(set).sort(function (a, b) {
      var ma = meta[a] || {}, mb = meta[b] || {};
      if (!!ma.favorite !== !!mb.favorite) return ma.favorite ? -1 : 1;
      var oa = ma.order != null ? Number(ma.order) : 9999;
      var ob = mb.order != null ? Number(mb.order) : 9999;
      if (oa !== ob) return oa - ob;
      return (counts[b] || 0) - (counts[a] || 0) || a.localeCompare(b);
    });
  }

  function viewSearch() {
    var q = ui.search;
    var catOpts = '<option value="">전체 분류</option>';
    var byParent = categoryGroupsMap(store.categories);
    categoryParentOrder(store.categories).forEach(function (p) {
      catOpts += '<optgroup label="' + esc(p) + '"><option value="parent:' + esc(p) + '"' + (q.category === 'parent:' + p ? ' selected' : '') + '>' + esc(p) + ' (대분류 전체)</option>';
      byParent[p].slice().sort(categorySortCmp).forEach(function (c) {
        catOpts += '<option value="' + esc(c.id) + '"' + (q.category === c.id ? ' selected' : '') + '>' + esc(p) + ' · ' + esc(c.name) + '</option>';
      });
      catOpts += '</optgroup>';
    });
    var tagOpts = optionsHtml(allTags().map(function (tg) { return [tg, '#' + tg]; }), q.tag, '전체 태그');
    var cardOpts = optionsHtml(store.cards.map(function (c) { return [c.id, c.name]; }), q.card, '전체 카드') + '<option value="none"' + (q.card === 'none' ? ' selected' : '') + '>카드 없음</option>';
    var bookOpts = '<option value="book"' + (q.scope === 'book' ? ' selected' : '') + '>' + esc(bookName(ui.bookId)) + ' (현재 가계부)</option>' +
      '<option value="all"' + (q.scope === 'all' ? ' selected' : '') + '>전체 가계부</option>' +
      store.books.slice().sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); }).map(function (b) {
        return '<option value="' + esc(b.id) + '"' + (q.scope === b.id ? ' selected' : '') + '>' + esc(displayBookName(b)) + '</option>';
      }).join('');
    var regOpts = optionsHtml([['은호', '은호'], ['소이', '소이'], ['공용', '공용']], q.registrant, '전체 등록자');

    var h = '';
    h += '<div class="card">' +
      '<div class="between mb8"><h3>🔎 거래 검색 <span class="muted small">복합 필터</span></h3><button type="button" class="btn xs" data-action="search-reset">초기화</button></div>' +
      '<div class="filter-grid">' +
        '<div class="field"><label>기간 시작</label><input type="date" class="input" data-search="from" value="' + esc(q.from) + '"></div>' +
        '<div class="field"><label>기간 끝</label><input type="date" class="input" data-search="to" value="' + esc(q.to) + '"></div>' +
        '<div class="field"><label>가계부</label><select class="select" data-search="scope">' + bookOpts + '</select></div>' +
        '<div class="field"><label>분류</label><select class="select" data-search="category">' + catOpts + '</select></div>' +
        '<div class="field"><label>태그</label><select class="select" data-search="tag">' + tagOpts + '</select></div>' +
        '<div class="field"><label>카드</label><select class="select" data-search="card">' + cardOpts + '</select></div>' +
        '<div class="field"><label>등록자</label><select class="select" data-search="registrant">' + regOpts + '</select></div>' +
        '<div class="field"><label>키워드 (가맹점·메모·원문)</label><input type="text" class="input" data-search="q" value="' + esc(q.q) + '" placeholder="예: 스타벅스"></div>' +
        '<div class="field"><label>금액 최소</label><input type="number" class="input" inputmode="numeric" data-search="min" value="' + esc(q.min) + '" placeholder="0"></div>' +
        '<div class="field"><label>금액 최대</label><input type="number" class="input" inputmode="numeric" data-search="max" value="' + esc(q.max) + '" placeholder="제한 없음"></div>' +
      '</div>' +
    '</div>' +
    '<div id="searchResults" class="mt12"></div>';
    return h;
  }

  function renderSearchResults() {
    var el = byId('searchResults');
    if (!el) return;
    var q = ui.search;
    var kw = (q.q || '').trim().toLowerCase();
    var min = q.min !== '' ? Number(q.min) : null;
    var max = q.max !== '' ? Number(q.max) : null;
    var list = store.transactions.filter(function (t) {
      if (q.scope === 'book' && !isAllBooks(ui.bookId) && t.bookId !== ui.bookId) return false;
      if (q.scope && q.scope !== 'book' && q.scope !== 'all' && t.bookId !== q.scope) return false;
      if (q.from && t.date < q.from) return false;
      if (q.to && t.date > q.to) return false;
      if (q.category) {
        if (q.category.indexOf('parent:') === 0) {
          var c0 = catById(t.categoryId);
          if (!c0 || c0.parent !== q.category.slice(7)) return false;
        } else if (t.categoryId !== q.category) return false;
      }
      if (q.tag && (t.tags || []).indexOf(q.tag) < 0) return false;
      if (q.card) {
        if (q.card === 'none') { if (t.cardId) return false; }
        else if (t.cardId !== q.card) return false;
      }
      if (q.registrant && ownerOfTxn(t) !== q.registrant) return false;
      if (min !== null && !isNaN(min) && t.amount < min) return false;
      if (max !== null && !isNaN(max) && t.amount > max) return false;
      if (kw) {
        var hay = [t.merchant, t.memo, t.rawSms, txnTitle(t), catLabel(t.categoryId)].join(' ').toLowerCase();
        if (hay.indexOf(kw) < 0) return false;
      }
      return true;
    });
    list.sort(function (a, b) {
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      var ta = a.time || '', tb = b.time || '';
      return ta < tb ? 1 : ta > tb ? -1 : 0;
    });
    var s = summarize(list);
    var filterOn = !!(q.from || q.to || q.category || q.tag || q.card || q.registrant || kw || q.min !== '' || q.max !== '' || (q.scope && q.scope !== 'book'));
    var h = '<div class="card">' +
      '<div class="between wrap mb8"><div><b>' + list.length + '건</b> <span class="muted small">검색 결과' + (filterOn ? ' · 필터 적용' : '') + '</span></div>' +
      '<div class="small"><span class="inc">수입 ' + fmtWon(s.income) + '</span> · <span class="exp">지출 ' + fmtWon(s.expense) + '</span> · <span class="sav">저축 ' + fmtWon(s.savings) + '</span> · 합계 ' + fmtWon(s.total) + '</div></div>';
    if (!list.length) {
      h += '<div class="empty"><span class="big">🔍</span>조건에 맞는 내역이 없어요.</div>';
    } else {
      var groups = {};
      list.forEach(function (t) { (groups[t.date] = groups[t.date] || []).push(t); });
      Object.keys(groups).forEach(function (d) {
        var daySum = summarize(groups[d]);
        h += '<div class="date-group-title"><span>' + esc(dateLabelKo(d)) + '</span><span class="muted small">' + (daySum.income > 0 ? '<span class="inc">+' + fmtNum(daySum.income) + '</span> ' : '') + (daySum.expense > 0 ? '<span class="exp">−' + fmtNum(daySum.expense) + '</span>' : '') + '</span></div>';
        h += '<div class="tx-list">' + groups[d].map(function (t) { return txItemHtml(t, { showBook: q.scope !== 'book' || isAllBooks(ui.bookId) }); }).join('') + '</div>';
      });
    }
    h += '</div>';
    el.innerHTML = h;
  }

  // ===========================================================================
  // 11. 뷰: 자산
  // ===========================================================================
  function viewAssets() {
    var assets = store.assets.slice().sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0) || a.name.localeCompare(b.name); });
    var total = 0;
    assets.forEach(function (a) { total += assetBalance(a); });
    var h = '';
    h += '<div class="between wrap mb8"><h3>🏦 자산 현황</h3><button type="button" class="btn sm primary" data-action="asset-add">＋ 자산 추가</button></div>';
    h += '<div class="kpi-grid" style="grid-template-columns:repeat(2,minmax(0,1fr))">' +
      '<div class="kpi"><div class="k-label">자산 합계</div><div class="k-value num">' + fmtWon(total) + '</div><div class="k-sub">등록 자산 ' + assets.length + '개</div></div>' +
      '<div class="kpi"><div class="k-label">통장·현금</div><div class="k-value num">' + fmtWon(assets.filter(function (a) { return a.type === 'bank_account' || a.type === 'cash'; }).reduce(function (s, a) { return s + assetBalance(a); }, 0)) + '</div><div class="k-sub">저축·투자 제외</div></div>' +
    '</div>';
    h += '<div class="grid-auto mt12">';
    if (!assets.length) h += '<div class="card"><div class="empty">등록된 자산이 없어요.</div></div>';
    assets.forEach(function (a) {
      var bal = assetBalance(a);
      var monthRange = periodRange(ui.month);
      var inSum = 0, outSum = 0;
      store.transactions.forEach(function (t) {
        if (t.date < monthRange.from || t.date > monthRange.to) return;
        if (t.kind === 'income' && t.assetId === a.id) inSum += t.amount;
        else if (t.kind === 'expense' && t.assetId === a.id) outSum += t.amount;
        else if (t.kind === 'transfer') {
          if (t.toAssetId === a.id) inSum += t.amount;
          if (t.assetId === a.id) outSum += t.amount;
        }
      });
      h += '<div class="card">' +
        '<div class="between"><div class="row"><div class="tx-icon">' + (a.type === 'savings' ? '🏦' : a.type === 'investment' ? '📈' : a.type === 'cash' ? '💵' : '🏧') + '</div>' +
        '<div><div class="bold">' + esc(a.name) + '</div><div class="small muted">' + esc(ASSET_TYPE_LABEL[a.type] || a.type) + (a.institution ? ' · ' + esc(a.institution) : '') + (a.accountMasked ? ' · ' + esc(a.accountMasked) : '') + '</div></div></div>' +
        '<div class="tx-actions"><button type="button" class="icon-btn" data-action="asset-edit" data-id="' + esc(a.id) + '" title="수정">✏️</button><button type="button" class="icon-btn" data-action="asset-delete" data-id="' + esc(a.id) + '" title="삭제">🗑️</button></div></div>' +
        '<div class="mt8"><div class="small muted">현재 잔액(자동 계산)</div><div class="bold num" style="font-size:19px">' + fmtWon(bal) + '</div></div>' +
        '<div class="small muted mt4">초기 ' + fmtWon(a.initialBalance) + ' · 이번 달 <span class="inc">+' + fmtShort(inSum) + '</span> / <span class="exp">−' + fmtShort(outSum) + '</span></div>' +
        (a.memo ? '<div class="note mt4">' + esc(a.memo) + '</div>' : '') +
      '</div>';
    });
    h += '</div>';
    h += '<p class="note mt12">현재 잔액 = 초기 잔액 + 수입 − 지출 ± 이체. 카드 결제는 계좌에서 바로 빠지지 않으며(즉시결제 카드는 카드 화면의 정산판에서 관리), 정산 완료는 거래의 정산 상태만 바꿉니다.</p>';
    return h;
  }

  // ===========================================================================
  // 12. 뷰: 카드 (실적 + 즉시결제 정산판)
  // ===========================================================================
  function viewCards() {
    var range = periodRange(ui.month);
    var h = '';
    // --- 복지카드 잔액(연간 한도에서 차감) — 월 실적 목표 카드와 섞이지 않게 카드 탭 맨 위 전용 영역 ---
    var welfareItems = [];
    store.cards.forEach(function (c) {
      if (c.active === false) return;
      var rawW = welfareConfigFor(c);
      if (!rawW || !rawW.enabled) return;
      welfareItems.push({ card: c, st: welfareState(c, rawW) });
    });
    if (welfareItems.length) {
      h += '<div class="section-head"><h2>🎁 복지카드 잔액 <span class="sub">연간 한도에서 쓸 때마다 차감</span></h2></div>';
      h += '<div class="welfare-list">';
      welfareItems.forEach(function (it) {
        var c = it.card, st = it.st, cfg = st.config;
        var usedPctTxt = welfarePctText(st.rawPct);
        // 게이지는 '남은 양'을 그린다 — 쓸수록 줄어들어 잔여가 적을수록 짧아진다(잔여 0원이면 완전히 빔).
        var remainPct = st.limit > 0 ? Math.max(0, Math.min(100, (st.remaining / st.limit) * 100)) : 0;
        var remPctTxt = welfarePctText(remainPct);
        var remPctShown = Math.round(remainPct * 10) / 10;
        // 잔여 40% 이상 청록(기본) · 15~39% 주황 · 15% 미만 빨강, 한도 초과는 빨강.
        var barCls = st.over > 0 ? ' over' : remPctShown < 15 ? ' low' : remPctShown < 40 ? ' warn' : '';
        // 0원보다 크면 0.3%처럼 아주 적어도 3px 슬리버가 보이게 한다(0원이면 폭 0%).
        var barThin = st.remaining > 0 ? ' has-remain' : '';
        h += '<div class="card welfare-card" data-welfare-card="' + esc(c.id) + '" data-welfare-limit="' + st.limit + '" data-welfare-used="' + st.used + '" data-welfare-remaining="' + st.remaining + '" data-welfare-extra="' + st.extraUsed + '" data-welfare-year="' + st.cycleYear + '" data-welfare-baseline="' + (st.baselineApplied ? '1' : '0') + '">' +
          '<div class="between wf-head"><div class="row wf-title"><span class="dot" style="background:' + esc(c.color || '#334155') + ';width:10px;height:10px"></span><b>' + esc(c.name) + '</b>' +
            (c.issuer ? '<span class="badge">' + esc(c.issuer) + '</span>' : '') + '<span class="badge accent">복지카드</span></div>' +
            '<button type="button" class="btn sm wf-edit-btn" data-action="welfare-edit" data-id="' + esc(c.id) + '">설정 수정</button></div>' +
          '<div class="wf-remain"><span class="wf-remain-label">잔여</span><b class="wf-remain-value num">' + fmtWon(st.remaining) + '</b><span class="wf-remain-of muted">/ ' + fmtWon(st.limit) + '</span></div>' +
          '<div class="progress wf-progress mt8' + barCls + barThin + '"><span style="width:' + remainPct.toFixed(1) + '%"></span></div>' +
          '<div class="between mt4 wf-pct-row"><span class="small muted wf-pct">잔여 ' + esc(remPctTxt) + '% · 사용 ' + esc(usedPctTxt) + '%' + (st.over > 0 ? ' · 한도 초과 ' + fmtWon(st.over) : '') + '</span></div>' +
          '<div class="small muted mt4 wf-detail">사용 ' + fmtWon(st.used) + ' · 매년 ' + esc(cfg.resetMonth) + '/1 초기화</div>' +
          (st.baselineApplied ? '<div class="small muted mt2 wf-baseline">기준일 ' + esc(cfg.baselineDate) + ' 기사용 ' + fmtWon(cfg.baselineUsed) + (st.extraUsed > 0 ? ' · 기준일 이후 +' + fmtWon(st.extraUsed) + ' 반영' : '') + '</div>' : (st.extraUsed > 0 ? '<div class="small muted mt2 wf-baseline">' + esc(st.cycleYear) + '년 사용 ' + fmtWon(st.extraUsed) + ' 반영</div>' : '')) +
        '</div>';
      });
      h += '</div>';
    }
    // --- 카드 실적 ---
    h += '<div class="section-head"><h2>💳 카드 실적 <span class="sub">' + esc(monthLabel(ui.month)) + ' · 전체 가계부 합산</span></h2><button type="button" class="btn sm" data-action="goto-cards-manage">카드 관리</button></div>';
    h += '<div class="card">';
    var activeCards = store.cards.filter(function (c) { return c.active !== false; });
    if (!activeCards.length) h += '<div class="empty">등록된 카드가 없어요.</div>';
    activeCards.forEach(function (c) {
      var r = cardPerfRange(c);
      var used = cardUsage(c.id, r.from, r.to);
      var target = Number(c.monthlyTarget) || 0;
      var pct = target > 0 ? Math.round(used / target * 100) : 0;
      var cls = pct >= 100 ? '' : pct >= 70 ? 'warn' : '';
      if (pct >= 100) cls = '';
      var over = pct >= 100;
      h += '<div class="card-perf card-perf-tap" role="button" tabindex="0" data-action="card-tab-drill" data-card-id="' + esc(c.id) + '" data-card-name="' + esc(c.name) + '" title="카드 사용 내역 보기" aria-label="' + esc(c.name + ' ' + fmtWon(used) + ' 사용 내역 보기') + '">' +
        '<div class="between"><div class="row"><span class="dot" style="background:' + esc(c.color || '#334155') + ';width:10px;height:10px"></span><b>' + esc(c.name) + '</b>' +
        (c.instant && c.type === 'instant' ? '' : '<span class="badge">' + esc(CARD_TYPE_LABEL[c.type] || c.type) + '</span>') +
        (c.issuer ? '<span class="badge">' + esc(c.issuer) + '</span>' : '') +
        (c.instant ? '<span class="badge warn">⚡ 즉시결제</span>' : '') + '</div>' +
        '<div class="right"><div class="bold num">' + fmtWon(used) + '</div><div class="small muted">' + (target > 0 ? '목표 ' + fmtWon(target) + ' · ' + pct + '%' : '목표 미설정') + '</div></div></div>' +
        (target > 0
          ? '<div class="progress mt8 ' + (over ? 'over' : cls) + '"><span style="width:' + Math.min(100, pct) + '%"></span></div>' +
            '<div class="small mt4 ' + (over ? 'okc' : 'muted') + '">' + (over ? '✓ 목표 달성! (+' + fmtWon(used - target) + ')' : '남은 실적 ' + fmtWon(target - used)) + ' · 기간 ' + esc(r.from) + ' ~ ' + esc(r.to) + '</div>'
          : '<div class="small muted mt4">기간 ' + esc(r.from) + ' ~ ' + esc(r.to) + ' · 이번 달 사용액</div>') +
        '<span class="cp-chev" aria-hidden="true">›</span>' +
      '</div>';
    });
    h += '</div>';

    // --- 즉시결제 정산판 ---
    var instantCards = activeCards.filter(function (c) { return c.instant; });
    var instantTxns = store.transactions.filter(function (t) {
      if (!t.instant || t.date < range.from || t.date > range.to) return false;
      var ic0 = t.cardId ? cardById(t.cardId) : null;
      return !!(ic0 && ic0.instant);
    }).sort(function (a, b) { return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
    var unsettled = instantTxns.filter(function (t) { return t.settlementStatus === 'unsettled'; });
    var settledT = instantTxns.filter(function (t) { return t.settlementStatus === 'settled'; });
    var sumUn = unsettled.reduce(function (s, t) { return s + t.amount; }, 0);
    var sumSe = settledT.reduce(function (s, t) { return s + t.amount; }, 0);

    h += '<div class="section-head"><h2>⚡ 즉시결제 정산판 <span class="sub">은호네이버 · 은호에너지 · 은호롯데 통합</span></h2></div>';
    h += '<div class="card">';
    h += '<div class="board-summary">' +
      '<div class="mini-stat"><div class="l">미정산</div><div class="v warnc">' + fmtWon(sumUn) + '</div></div>' +
      '<div class="mini-stat"><div class="l">정산 완료</div><div class="v okc">' + fmtWon(sumSe) + '</div></div>' +
      '<div class="mini-stat"><div class="l">이번 달 합계</div><div class="v">' + fmtWon(sumUn + sumSe) + '</div></div>' +
    '</div>';
    h += '<div class="chip-row mb8">' +
      '<button type="button" class="chip' + (ui.cardBoardFilter === 'all' ? ' active' : '') + '" data-action="board-filter" data-card="all">전체</button>' +
      instantCards.map(function (c) {
        var cnt = instantTxns.filter(function (t) { return t.cardId === c.id; }).length;
        return '<button type="button" class="chip' + (ui.cardBoardFilter === c.id ? ' active' : '') + '" data-action="board-filter" data-card="' + esc(c.id) + '">' + esc(c.name) + ' ' + cnt + '</button>';
      }).join('') +
    '</div>';
    // 카드별 요약 헤더
    instantCards.forEach(function (c) {
      var list = instantTxns.filter(function (t) { return t.cardId === c.id; });
      var un = list.filter(function (t) { return t.settlementStatus === 'unsettled'; }).reduce(function (s, t) { return s + t.amount; }, 0);
      var se = list.filter(function (t) { return t.settlementStatus === 'settled'; }).reduce(function (s, t) { return s + t.amount; }, 0);
      var asset = c.settlementAssetId ? assetById(c.settlementAssetId) : null;
      h += '<div class="board-card-head"><span class="dot" style="background:' + esc(c.color || '#334155') + ';width:10px;height:10px"></span><b>' + esc(c.name) + '</b>' +
        '<span class="badge">' + list.length + '건</span>' +
        '<span class="badge warn">미정산 ' + fmtWon(un) + '</span>' +
        '<span class="badge ok">정산 ' + fmtWon(se) + '</span>' +
        '<span class="note">' + (c.settlementDay ? '매월 ' + c.settlementDay + '일' : '정산일 미설정') + (asset ? ' · ' + esc(asset.name) + ' 출금' : '') + '</span></div>';
    });
    var boardList = instantTxns.filter(function (t) { return ui.cardBoardFilter === 'all' || t.cardId === ui.cardBoardFilter; });
    if (!boardList.length) {
      h += '<div class="empty"><span class="big">⚡</span>이번 달 즉시결제 내역이 없어요.</div>';
    } else {
      h += '<div class="master-list">';
      boardList.forEach(function (t) {
        var c = cardById(t.cardId);
        var isSettled = t.settlementStatus === 'settled';
        h += '<div class="board-item">' +
          '<div class="sr-main">' +
            '<div class="sr-title">' + esc(t.merchant || catLabel(t.categoryId)) + ' <span class="badge">' + esc(c ? c.name : '카드') + '</span></div>' +
            '<div class="sr-sub">' + esc(t.date + (t.time ? ' ' + t.time : '')) + ' · ' + esc(catLabel(t.categoryId)) + ' · ' + esc(bookName(t.bookId)) + (isSettled && t.settledDate ? ' · ' + esc(t.settledDate) + ' 정산' : '') + '</div>' +
          '</div>' +
          '<div class="right"><div class="bold num">' + fmtWon(t.amount) + '</div>' +
            '<div class="mt4">' + (isSettled
              ? '<span class="badge ok">정산 완료</span> <button type="button" class="btn xs" data-action="unsettle" data-id="' + esc(t.id) + '">정산 취소</button>'
              : '<button type="button" class="btn xs primary" data-action="settle" data-id="' + esc(t.id) + '">정산 완료</button>') + '</div></div>' +
        '</div>';
      });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  // ===========================================================================
  // 13. 뷰: 예산
  // ===========================================================================
  function viewBudgets() {
    var range = periodRange(ui.month);
    var allMode = isAllBooks(ui.bookId);
    var txns = txnsFor(ui.bookId, range.from, range.to);
    var monthBudgets = store.budgets.filter(function (b) { return b.month === ui.month && (allMode || b.bookId === ui.bookId); });
    var totalBudget = null, catBudgets = [];
    if (allMode) {
      var totalSum = monthBudgets.filter(function (b) { return !b.categoryId; }).reduce(function (s, b) { return s + (Number(b.amount) || 0); }, 0);
      if (totalSum > 0) totalBudget = { id: '', amount: totalSum, _agg: true };
      var catAgg = {};
      monthBudgets.forEach(function (b) {
        if (!b.categoryId) return;
        if (!catAgg[b.categoryId]) catAgg[b.categoryId] = { id: '', categoryId: b.categoryId, amount: 0, _agg: true };
        catAgg[b.categoryId].amount += Number(b.amount) || 0;
      });
      catBudgets = Object.keys(catAgg).map(function (k) { return catAgg[k]; });
    } else {
      totalBudget = monthBudgets.filter(function (b) { return !b.categoryId; })[0] || null;
      catBudgets = monthBudgets.filter(function (b) { return !!b.categoryId; });
    }

    function spentFor(pred, kind) {
      var want = kind || 'expense';
      var sum = 0;
      txns.forEach(function (t) {
        if (t.kind !== want) return;
        if (pred(t)) sum += t.amount;
      });
      return sum;
    }

    var h = '';
    h += '<div class="card">' +
      '<div class="between wrap mb8">' +
        '<div class="row"><button type="button" class="btn sm" data-action="month-prev" aria-label="이전 달">‹</button><b class="nowrap">' + esc(monthLabel(ui.month)) + ' 예산</b><button type="button" class="btn sm" data-action="month-next" aria-label="다음 달">›</button>' + (allMode ? ' <span class="badge accent">통합 · 4개 합산</span>' : '') + '</div>' +
        '<button type="button" class="btn sm primary" data-action="budget-add">＋ 예산 항목</button>' +
      '</div>' +
      (allMode ? '<p class="note mb8">통합 보기에는 4개 가계부의 예산을 합산해 보여요. 개별 수정·삭제는 해당 가계부를 선택한 뒤 할 수 있어요.</p>' : '');
    if (totalBudget) {
      var spentAll = spentFor(function () { return true; });
      var pctAll = totalBudget.amount > 0 ? Math.round(spentAll / totalBudget.amount * 100) : 0;
      h += '<div class="between"><div><div class="small muted">' + esc(bookName(ui.bookId)) + ' · 총 예산</div>' +
        '<div class="bold num" style="font-size:20px">' + fmtWon(spentAll) + ' <span class="muted small">/ ' + fmtWon(totalBudget.amount) + '</span></div></div>' +
        '<div class="right"><div class="bold ' + (pctAll >= 100 ? 'exp' : pctAll >= 70 ? 'warnc' : 'okc') + '">' + pctAll + '%</div>' +
        (totalBudget._agg ? '' : '<button type="button" class="btn xs" data-action="budget-edit" data-id="' + esc(totalBudget.id) + '">수정</button>') + '</div></div>' +
        '<div class="progress mt8 ' + (pctAll >= 100 ? 'over' : pctAll >= 70 ? 'warn' : '') + '"><span style="width:' + Math.min(100, pctAll) + '%"></span></div>' +
        '<div class="small mt4 ' + (pctAll >= 100 ? 'exp' : 'muted') + '">' + (pctAll >= 100 ? '초과 ' + fmtWon(spentAll - totalBudget.amount) : '남은 예산 ' + fmtWon(totalBudget.amount - spentAll)) + '</div>';
    } else {
      h += '<div class="empty">이 가계부의 ' + esc(monthLabel(ui.month)) + ' 총 예산이 없어요. “＋ 예산 항목”으로 추가해 보세요.</div>';
    }
    h += '</div>';

    h += '<div class="card"><div class="between mb8"><h3>분류별 예산</h3><span class="note">지출률 = 분류 지출 ÷ 예산</span></div>';
    if (!catBudgets.length) {
      h += '<div class="empty">분류별 예산 항목이 없어요.</div>';
    } else {
      catBudgets.slice().sort(function (a, b) {
        var ca = catById(a.categoryId), cb = catById(b.categoryId);
        return ((ca && ca.sortOrder) || 0) - ((cb && cb.sortOrder) || 0);
      }).forEach(function (b) {
        var c = catById(b.categoryId);
        // 저축(상조·청약·적금) 분류의 예산은 지출이 아닌 저축(kind='transfer') 실적으로 센다.
        var savBudget = isSavingsCategory(c);
        var spent = savBudget ? spentFor(function (t) { return t.categoryId === b.categoryId; }, 'transfer') : spentFor(function (t) { return t.categoryId === b.categoryId; });
        var pct = b.amount > 0 ? Math.round(spent / b.amount * 100) : 0;
        var over = pct >= 100;
        h += '<div class="card-perf">' +
          '<div class="between"><div class="row"><span>' + (c ? (PARENT_EMOJI[c.parent] || '📌') : '📌') + '</span><div><div class="bold">' + esc(c ? c.name : '삭제된 분류') + '</div><div class="small muted">' + esc(c ? c.parent : '') + '</div></div></div>' +
          '<div class="right"><div class="bold num">' + fmtWon(spent) + ' <span class="muted small">/ ' + fmtWon(b.amount) + '</span></div>' +
          '<div class="small ' + (over ? 'exp' : pct >= 70 ? 'warnc' : 'okc') + '">' + pct + '%' + (over ? ' · 초과 ' + fmtWon(spent - b.amount) : '') + '</div></div></div>' +
          '<div class="progress mt8 ' + (over ? 'over' : pct >= 70 ? 'warn' : '') + '"><span style="width:' + Math.min(100, pct) + '%"></span></div>' +
          '<div class="row mt4" style="justify-content:flex-end">' + (b._agg ? '<span class="small muted">합산</span>' : '<button type="button" class="btn xs" data-action="budget-edit" data-id="' + esc(b.id) + '">수정</button><button type="button" class="btn xs danger" data-action="budget-delete" data-id="' + esc(b.id) + '">삭제</button>') + '</div>' +
        '</div>';
      });
    }
    h += '</div>';
    return h;
  }

  // ===========================================================================
  // 14. 뷰: 통계 (수입/지출/이체 · 분류그룹/분류 · 도넛+목록 드릴다운 · 추이)
  // ===========================================================================
  function statsKindLabel(k) { return KIND_LABEL[k] || k; }
  function statsUserAllowed(t) {
    if (isAllBooks(ui.bookId)) return true; // 통합 보기 = 4개 가계부 전체 합산
    var o = ownerOfTxn(t);
    if (o === '공용') return true;
    var f = ui.statsUsers || {};
    if (f[o] === undefined) return true;
    return !!f[o];
  }
  function statsGroupKey(t, level) {
    var c = catById(t.categoryId);
    if (level === 'cat') return t.categoryId ? ('cat:' + t.categoryId) : ('cat:none:' + (t.kind === 'transfer' ? '저축' : '미분류'));
    var g = c ? c.parent : (t.kind === 'transfer' ? '저축' : '미분류');
    return 'group:' + g;
  }
  function statsGroupLabel(t, level, key) {
    if (level === 'cat') {
      var c = catById(t.categoryId);
      if (c) return (PARENT_EMOJI[c.parent] || '📌') + ' ' + c.parent + ' · ' + c.name;
      return t.kind === 'transfer' ? '🏦 저축' : '📎 미분류';
    }
    if (key.indexOf('group:') === 0) {
      var g = key.slice(6);
      return (PARENT_EMOJI[g] || (g === '저축' ? '🏦' : '📌')) + ' ' + g;
    }
    return key;
  }

  // 통계 도넛 라벨·가운데 금액 맞춤 도우미
  var _measureCanvasCtx = null;
  function bodyFontFamily() {
    try { return getComputedStyle(document.body).fontFamily || 'sans-serif'; } catch (e) { return 'sans-serif'; }
  }
  function measureCanvasText(txt, font) {
    try {
      if (!_measureCanvasCtx) _measureCanvasCtx = document.createElement('canvas').getContext('2d');
      _measureCanvasCtx.font = font;
      return _measureCanvasCtx.measureText(String(txt || '')).width;
    } catch (e) { return String(txt || '').length * 10; }
  }
  function donutValueFontSize(txt) {
    // 도넛 안쪽 구멍 지름 84px(반지름 54 - 획 두께 12 → 42*2) 안에 좌우 여유를 두고 들어가도록 14px 기준으로 축소
    var base = 14, maxW = 66;
    var w = measureCanvasText(txt, '800 ' + base + 'px ' + bodyFontFamily());
    if (w > 0) return Math.max(8, Math.min(base, Math.floor(base * maxW / w * 10) / 10));
    return Math.max(8, Math.min(base, Math.floor(100 / Math.max(1, String(txt || '').length) * 10) / 10));
  }
  function statsNameEmoji(name) {
    var t = String(name || '');
    var sp = t.indexOf(' ');
    if (sp > 0) return { ic: t.slice(0, sp), txt: t.slice(sp + 1) };
    return { ic: '📌', txt: t };
  }
  function statsLeafName(g, level) {
    var nm = String((g && g.name) || '').replace(/^\S+\s+/, '');
    if (level === 'cat' && nm.lastIndexOf(' · ') >= 0) nm = nm.slice(nm.lastIndexOf(' · ') + 3);
    return nm || '기타';
  }
  function donutCalloutsHtml(items) {
    // 지시선·외부 라벨 좌표계: viewBox 0 0 340 220 · 도넛 중심 (170,110) · 링 바깥 반지름 66(r54 + 획24/2)
    // 각 조각 바깥으로 꺾은 지시선을 긋고, 바깥쪽에 1줄 분류명 / 2줄 퍼센트를 수평으로 표시한다.
    var CX = 170, CY = 110, R_START = 67.5, ELBOW_X = 82, AXIS_X = 96, LABEL_X = 99;
    var TOP_Y = 10, BOT_Y = 210, GAP = 28, MAX_LABEL_W = 66;
    var sides = { right: [], left: [] };
    (items || []).forEach(function (it) {
      var rad = it.midDeg * Math.PI / 180;
      var sinA = Math.sin(rad), cosA = Math.cos(rad);
      // midDeg 는 12시 방향 0도에서 시계 방향 — 오른쪽 반원은 sin >= 0
      var side = sinA >= 0 ? 'right' : 'left';
      sides[side].push({ it: it, sin: sinA, cos: cosA, y: CY - 70 * cosA });
    });
    ['right', 'left'].forEach(function (sd) {
      var arr = sides[sd];
      if (!arr.length) return;
      arr.sort(function (a, b) { return a.y - b.y; });
      // 위→아래로 최소 간격 확보 → 아래 경계로 넘치면 아래→위로 당기기 → 그래도 위로 넘치면 아래로 밀기
      for (var i = 1; i < arr.length; i++) { if (arr[i].y < arr[i - 1].y + GAP) arr[i].y = arr[i - 1].y + GAP; }
      arr[arr.length - 1].y = Math.min(arr[arr.length - 1].y, BOT_Y);
      for (var j = arr.length - 2; j >= 0; j--) arr[j].y = Math.min(arr[j].y, arr[j + 1].y - GAP);
      if (arr[0].y < TOP_Y) {
        var shift = Math.min(TOP_Y - arr[0].y, BOT_Y - arr[arr.length - 1].y);
        if (shift > 0) arr.forEach(function (a) { a.y += shift; });
      }
    });
    var out = '';
    ['right', 'left'].forEach(function (sd) {
      var sgn = sd === 'right' ? 1 : -1;
      var anchor = sd === 'right' ? 'start' : 'end';
      sides[sd].forEach(function (a) {
        var it = a.it;
        var sx = CX + sgn * Math.abs(a.sin) * R_START;
        var sy = CY - a.cos * R_START;
        var ex = CX + sgn * ELBOW_X, ey = a.y;
        var hx = CX + sgn * AXIS_X, lx = CX + sgn * LABEL_X;
        var nameW = measureCanvasText(it.name, '800 11px ' + bodyFontFamily());
        var nameFs = (nameW > MAX_LABEL_W && nameW > 0) ? Math.max(8, Math.floor(11 * MAX_LABEL_W / nameW * 10) / 10) : 11;
        out += '<g class="donut-callout" data-key="' + esc(it.key) + '" data-name="' + esc(it.name) + '" data-pct="' + it.pctVal + '" data-pct-int="' + it.pct + '" data-side="' + sd + '">' +
          '<polyline class="donut-callout-line" points="' + sx.toFixed(1) + ',' + sy.toFixed(1) + ' ' + ex.toFixed(1) + ',' + ey.toFixed(1) + ' ' + hx.toFixed(1) + ',' + ey.toFixed(1) + '" fill="none" stroke="' + it.color + '"/>' +
          '<circle class="donut-callout-dot" cx="' + sx.toFixed(1) + '" cy="' + sy.toFixed(1) + '" r="1.7" fill="' + it.color + '"/>' +
          '<text class="donut-callout-name" x="' + lx.toFixed(1) + '" y="' + (ey - 2).toFixed(1) + '" text-anchor="' + anchor + '"' + (nameFs < 11 ? ' style="font-size:' + nameFs + 'px"' : '') + '>' + esc(it.name) + '</text>' +
          '<text class="donut-callout-pct" x="' + lx.toFixed(1) + '" y="' + (ey + 10).toFixed(1) + '" text-anchor="' + anchor + '">' + it.pct + '%</text>' +
        '</g>';
      });
    });
    return out ? '<svg class="donut-callouts" viewBox="0 0 340 220" preserveAspectRatio="xMidYMid meet" aria-hidden="true">' + out + '</svg>' : '';
  }

  function viewStats() {
    var range = periodRange(ui.month);
    var kind = ui.statsKind || 'expense';
    var level = ui.statsLevel || 'group';
    var mode = ui.statsMode || 'breakdown';
    var monthTxns = txnsFor(ui.bookId, range.from, range.to);
    var base = monthTxns.filter(function (t) { return t.kind === kind; });
    var filtered = base.filter(statsUserAllowed);
    var total = filtered.reduce(function (s, t) { return s + t.amount; }, 0);

    // --- 상단 월 이동 + 컴팩트 필터 (2~3줄) ---
    var h = '';
    h += '<div class="card stats-top-card" id="statsTopCard">' +
      '<div class="stats-top-row stats-head-row">' +
        '<div class="month-nav" role="group" aria-label="월 이동">' +
          '<button type="button" class="mn-btn" data-action="month-prev" aria-label="이전 달">‹</button>' +
          '<b class="stats-month-lbl nowrap">' + esc(monthLabel(ui.month)) + ' 통계</b>' +
          '<button type="button" class="mn-btn" data-action="month-next" aria-label="다음 달">›</button>' +
        '</div>' +
      '</div>' +
      '<div class="stats-toolbar compact">' +
        '<div class="stats-row stats-row-modes">' +
          '<div class="seg" role="tablist" aria-label="통계 보기" id="statsModeSeg">' +
            '<button type="button" class="' + (mode === 'breakdown' ? 'active' : '') + '" data-action="stats-mode" data-val="breakdown">분류</button>' +
            '<button type="button" class="' + (mode === 'trend' ? 'active' : '') + '" data-action="stats-mode" data-val="trend">추이</button>' +
          '</div>' +
          '<div class="seg" role="tablist" aria-label="분류 단위" id="statsLevelSeg">' +
            '<button type="button" class="' + (level === 'group' ? 'active' : '') + '" data-action="stats-level" data-val="group">분류그룹</button>' +
            '<button type="button" class="' + (level === 'cat' ? 'active' : '') + '" data-action="stats-level" data-val="cat">분류</button>' +
          '</div>' +
          '<div class="seg" role="tablist" aria-label="지출 수입 저축" id="statsKindSeg">' +
            ['expense', 'income', 'transfer'].map(function (k) {
              return '<button type="button" class="' + (kind === k ? 'active' : '') + '" data-action="stats-kind" data-val="' + k + '">' + statsKindLabel(k) + '</button>';
            }).join('') +
          '</div>' +
        '</div>' +
      '</div>' +
    '</div>';

    if (mode === 'trend') {
      // ------------------ 추이 보기 (월별 지출/수입/이체) ------------------
      var months6 = [];
      for (var i = 5; i >= 0; i--) months6.push(addMonths(ui.month, -i));
      var trows = months6.map(function (mk) {
        var rr = periodRange(mk);
        var list = txnsFor(ui.bookId, rr.from, rr.to).filter(statsUserAllowed);
        var inc = 0, exp = 0, trf = 0;
        list.forEach(function (t) {
          if (t.kind === 'income') inc += t.amount;
          else if (t.kind === 'expense') exp += t.amount;
          else if (t.kind === 'transfer') trf += t.amount;
        });
        return { mk: mk, income: inc, expense: exp, transfer: trf };
      });
      var maxV = 1;
      trows.forEach(function (r) { maxV = Math.max(maxV, r.income, r.expense, r.transfer); });
      h += '<div class="card" id="statsTrendCard">' +
        '<div class="between mb8"><h3>📈 최근 6개월 추이</h3></div>' +
        '<div class="trend" id="statsTrendChart">' +
          trows.map(function (r) {
            return '<div class="trend-col" data-month="' + r.mk + '"><div class="trend-bars">' +
              '<span class="trend-bar" style="height:' + Math.max(2, Math.round(r.income / maxV * 100)) + '%" title="수입 ' + fmtWon(r.income) + '"></span>' +
              '<span class="trend-bar exp" style="height:' + Math.max(2, Math.round(r.expense / maxV * 100)) + '%" title="지출 ' + fmtWon(r.expense) + '"></span>' +
              '<span class="trend-bar trf" style="height:' + Math.max(2, Math.round(r.transfer / maxV * 100)) + '%" title="저축 ' + fmtWon(r.transfer) + '"></span>' +
            '</div><span class="trend-lbl">' + Number(r.mk.slice(5, 7)) + '월</span></div>';
          }).join('') +
        '</div>' +
        '<div class="row small muted mt8" style="gap:12px;flex-wrap:wrap"><span><span class="dot" style="background:var(--income);margin-right:4px"></span>수입</span><span><span class="dot" style="background:var(--expense);margin-right:4px"></span>지출</span><span><span class="dot" style="background:var(--saving);margin-right:4px"></span>저축</span></div>' +
        '<div class="trend-month-list mt8" id="statsTrendList">' +
          trows.map(function (r, idx) {
            var prev = idx > 0 ? trows[idx - 1] : null;
            var curVal = kind === 'income' ? r.income : kind === 'expense' ? r.expense : r.transfer;
            var prevVal = prev ? (kind === 'income' ? prev.income : kind === 'expense' ? prev.expense : prev.transfer) : null;
            var chg = '';
            if (prev) {
              var diff = curVal - prevVal;
              if (prevVal === 0) chg = diff === 0 ? '<span class="muted">—</span>' : '<span class="' + (diff > 0 ? 'exp' : 'inc') + '">' + (diff > 0 ? '▲ ' : '▼ ') + fmtShort(Math.abs(diff)) + '</span>';
              else {
                var pct = Math.round(diff / prevVal * 1000) / 10;
                chg = '<span class="' + (diff > 0 ? 'exp' : diff < 0 ? 'inc' : 'muted') + '">' + (diff > 0 ? '▲ ' : diff < 0 ? '▼ ' : '') + Math.abs(pct) + '%</span>';
              }
            }
            return '<div class="trend-month-row" data-month="' + r.mk + '">' +
              '<span class="tm-m">' + Number(r.mk.slice(5, 7)) + '월</span>' +
              '<span class="tm-vals"><span class="inc">수입 ' + fmtShort(r.income) + '</span><span class="exp">지출 ' + fmtShort(r.expense) + '</span><span class="sav">저축 ' + fmtShort(r.transfer) + '</span></span>' +
              '<span class="tm-chg">' + chg + '</span>' +
            '</div>';
          }).join('') +
        '</div>' +
      '</div>';
      return h;
    }

    // ------------------ 분류 보기 (도넛 + 조각 라벨 + 통합 목록 + 인라인 드릴다운) ------------------
    var byKey = {};
    filtered.forEach(function (t) {
      var k = statsGroupKey(t, level);
      if (!byKey[k]) byKey[k] = { key: k, amount: 0, count: 0, sample: t };
      byKey[k].amount += t.amount;
      byKey[k].count += 1;
    });
    var groups = Object.keys(byKey).map(function (k) { return byKey[k]; })
      .sort(function (a, b) { return b.amount - a.amount; });
    groups.forEach(function (g, i) { g.name = statsGroupLabel(g.sample, level, g.key); g.color = PALETTE[i % PALETTE.length]; });
    var top = groups.slice(0, 7);
    var rest = groups.slice(7).reduce(function (s, g) { return s + g.amount; }, 0);
    var donutItems = top.map(function (g) { return { key: g.key, name: g.name, amount: g.amount, color: g.color }; });
    if (rest > 0) donutItems.push({ key: 'rest', name: '기타', amount: rest, color: '#94a3b8' });

    var r = 54, circ = 2 * Math.PI * r;
    var off = 0;
    var segs = '';
    var calloutItems = [];
    var cumFrac = 0;
    donutItems.forEach(function (g) {
      var frac = total > 0 ? g.amount / total : 0;
      var len = frac * circ;
      if (len > 0) {
        segs += '<circle cx="84" cy="84" r="' + r + '" fill="none" stroke="' + g.color + '" stroke-width="24" stroke-dasharray="' + len.toFixed(2) + ' ' + (circ - len).toFixed(2) + '" stroke-dashoffset="' + (-off).toFixed(2) + '"></circle>';
      }
      var pctInt = total > 0 ? Math.round(frac * 100) : 0;
      // 1% 미만으로 반올림되는 미세 조각은 라벨 생략(지시선이 겹치지 않게) — 그 외에는 모두 바깥 라벨 표시
      if (frac > 0 && pctInt >= 1) {
        calloutItems.push({ key: g.key, name: g.key === 'rest' ? '기타' : statsLeafName(g, level), pct: pctInt, pctVal: round1(frac * 100), color: g.color, midDeg: (cumFrac + frac / 2) * 360 });
      }
      off += len;
      cumFrac += frac;
    });
    var calloutsHtml = donutCalloutsHtml(calloutItems);
    if (!segs) segs = '<circle cx="84" cy="84" r="' + r + '" fill="none" stroke="#e9e5db" stroke-width="24"></circle>';
    var centerLabel = kind === 'expense' ? '총 지출' : (kind === 'income' ? '총 수입' : '총 저축');
    var centerTxt = fmtWon(total);
    var centerFs = donutValueFontSize(centerTxt);

    // 상단 도넛 카드 — 조각 바깥 지시선·외부 2줄 라벨(분류명 / %) · 가운데 금액은 구멍 안에 맞춤 · 별도 범례 없음
    h += '<div class="card" id="statsDonutCard">' +
      '<div class="donut-wrap">' +
        '<div class="donut-chart" data-chart-w="340" data-chart-h="220">' +
          calloutsHtml +
          '<div class="donut-box" data-hole-diameter="84" data-ring-r="54"><svg viewBox="0 0 168 168" aria-hidden="true">' + segs + '</svg>' +
            '<div class="donut-center"><div class="l">' + centerLabel + '</div><div class="v num" style="font-size:' + centerFs + 'px">' + esc(centerTxt) + '</div></div></div>' +
        '</div>' +
      '</div>' +
    '</div>';

    // 분류그룹별/분류별 지출 — 유일한 목록 카드 (2줄: 색상 점 + 아이콘 + 이름 전체 / 금액·%·N건 · 아래 100% 막대바)
    h += '<div class="card" id="statsListCard"><div class="between mb8"><h3>' + (level === 'group' ? '분류그룹' : '분류') + '별 ' + esc(statsKindLabel(kind)) + '</h3></div>';
    if (!groups.length) h += '<div class="empty">' + statsKindLabel(kind) + ' 내역이 없어요.</div>';
    else {
      var maxAmt = groups[0].amount || 1;
      h += '<div class="stats-bar-list">';
      groups.forEach(function (g) {
        var pct = total > 0 ? round1(g.amount / total * 100) : 0;
        var isSel = ui.statsDrill && ui.statsDrill.level === level && ui.statsDrill.key === g.key;
        var parts = statsNameEmoji(g.name);
        h += '<div class="bar-row stats-bar-row tap' + (isSel ? ' sel' : '') + '" role="button" tabindex="0" data-action="stats-drill" data-key="' + esc(g.key) + '" aria-label="' + esc(parts.txt + ' 상세 보기') + '">' +
          '<span class="sbr-main"><span class="dot sbr-dot" style="background:' + g.color + '"></span><span class="sbr-ic" aria-hidden="true">' + esc(parts.ic) + '</span><span class="sbr-name">' + esc(parts.txt) + '</span></span>' +
          '<span class="sbr-val"><b class="sbr-amount">' + fmtWon(g.amount) + '</b><span class="sbr-sub">' + pct + '% · ' + g.count + '건</span></span>' +
          '<span class="bar-track"><span class="bar-fill" style="width:' + (g.amount / maxAmt * 100).toFixed(1) + '%;background:' + g.color + '"></span></span>' +
        '</div>';
        // 항목을 탭하면 바로 그 아래에 해당 거래 내역을 인라인 표시 (닫기 버튼 포함)
        if (isSel) h += statsDrillHtml(filtered, level);
      });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  function statsDrillHtml(filtered, level) {
    var d = ui.statsDrill;
    if (!d || d.level !== level) return '';
    var list = filtered.filter(function (t) { return statsGroupKey(t, level) === d.key; })
      .sort(function (a, b) { return a.date < b.date ? 1 : a.date > b.date ? -1 : 0; });
    var s = summarize(list);
    var label = d.label || '분류';
    var h = '<div class="stats-drill" id="statsDrillPanel">' +
      '<div class="drill-head"><div><b>' + esc(label) + '</b> <span class="muted small">' + list.length + '건 · ' + fmtWon(list.reduce(function (sum, t) { return sum + t.amount; }, 0)) + '</span>' +
      (list.length ? (ui.statsKind === 'transfer' ? ' <span class="small muted sav">저축 ' + fmtWon(s.savings) + '</span>' : ' <span class="small muted">지출 ' + fmtWon(s.expense) + '</span>') : '') +
      '</div><button type="button" class="btn xs" data-action="stats-drill-clear">닫기</button></div>';
    if (!list.length) h += '<div class="empty">해당 분류의 거래가 없어요.</div>';
    else h += '<div class="tx-list">' + list.slice(0, 60).map(function (t) { return txItemHtml(t, { showDate: true, showBook: isAllBooks(ui.bookId) }); }).join('') + '</div>' + (list.length > 60 ? '<p class="note mt4">최근 60건만 표시합니다 (전체 ' + list.length + '건).</p>' : '');
    h += '</div>';
    return h;
  }

  // ===========================================================================
  // 15. 뷰: 태그 리포트 (커스텀 그룹 · 리포트: 항목/추이/카드별)
  // ===========================================================================
  function tagReportRange(period) {
    function back(n) { var rn = periodRange(addMonths(ui.month, -(n - 1))); var r0 = periodRange(ui.month); return { from: rn.from, to: r0.to }; }
    if (period === '3m') return back(3);
    if (period === '6m') return back(6);
    if (period === '12m') return back(12);
    if (period === 'all') return { from: '0000-01-01', to: '9999-12-31' };
    return periodRange(ui.month);
  }
  function tagReportList(report) {
    var rr = tagReportRange(report.period || 'month');
    var list = txnsFor(ui.bookId, rr.from, rr.to);
    var rf = (report.tags || []).filter(Boolean);
    if (rf.length) list = list.filter(function (t) { return (t.tags || []).some(function (x) { return rf.indexOf(x) >= 0; }); });
    return list;
  }
  function tagTotalBody(list, report) {
    var map = {};
    list.forEach(function (t) {
      (t.tags || []).forEach(function (tg) {
        if (!map[tg]) map[tg] = { tag: tg, count: 0, expense: 0, income: 0 };
        map[tg].count += 1;
        if (t.kind === 'expense') map[tg].expense += t.amount;
        else if (t.kind === 'income') map[tg].income += t.amount;
      });
    });
    var rows = Object.keys(map).map(function (k) { return map[k]; }).sort(function (a, b) { return b.expense - a.expense || b.count - a.count; });
    if (!rows.length) return '<div class="empty">이 기간에 태그가 붙은 내역이 없어요.</div>';
    var periodTxt = tagReportPeriodTxt(report);
    var h = '<div class="row small muted mb8"><span>태그 ' + rows.length + '개</span><span>·</span><span>지출 합계 기준</span>' + (savingsSumOfList(list) > 0 ? '<span>·</span><span class="sav">저축 ' + fmtWon(savingsSumOfList(list)) + ' 별도</span>' : '') + '</div>';
    h += '<div class="tag-total-list">';
    rows.slice(0, 12).forEach(function (r) {
      var tc = tagColor(r.tag);
      var isExp = r.expense >= r.income;
      var amt = isExp ? r.expense : r.income;
      h += '<button type="button" class="tag-total-card" data-action="tag-search" data-tag="' + esc(r.tag) + '" title="이 태그로 검색">' +
        '<span class="tt-ic" style="border-color:' + tc + ';color:' + tc + ';background:' + tc + '14">#</span>' +
        '<span class="tt-main">' +
          '<span class="tt-top"><b class="tt-name">#' + esc(r.tag) + '</b><span class="badge ' + (isExp ? 'expense' : 'blue') + '">' + (isExp ? '지출' : '수입') + '</span></span>' +
          '<span class="tt-meta"><span class="tt-period">' + esc(periodTxt) + '</span><span>·</span><span>' + r.count + '건</span></span>' +
          '<span class="tt-pills"><span class="tt-pill" style="border-color:' + tc + ';color:' + tc + ';background:' + tc + '0d">#' + esc(r.tag) + '</span></span>' +
        '</span>' +
        '<span class="tt-right"><b class="tt-amount">' + fmtWon(amt) + '</b><span class="tt-count">' + r.count + '건</span></span>' +
      '</button>';
    });
    h += '</div>';
    return h;
  }
  function tagTrendBody(list) {
    var months6 = [];
    for (var i = 5; i >= 0; i--) months6.push(addMonths(ui.month, -i));
    var rf = list._reportTags || [];
    var rows = months6.map(function (mk) {
      var rr = periodRange(mk);
      var sum = 0, cnt = 0;
      store.transactions.forEach(function (t) {
        if (!bookTxnMatch(t, ui.bookId) || t.date < rr.from || t.date > rr.to) return;
        if (!(t.tags || []).length) return;
        if (rf.length && !(t.tags || []).some(function (x) { return rf.indexOf(x) >= 0; })) return;
        if (t.kind === 'expense') { sum += t.amount; cnt += 1; }
      });
      return { mk: mk, amount: sum, count: cnt };
    });
    var maxAmt = Math.max.apply(null, rows.map(function (r) { return r.amount; }).concat([1]));
    if (!rows.some(function (r) { return r.amount > 0; })) return '<div class="empty">최근 6개월 태그 지출 내역이 없어요.</div>';
    var W = 340, H = 166, padL = 24, padR = 24, top = 36, bottom = 38;
    var plotBottom = H - bottom;
    var step = (W - padL - padR) / (rows.length - 1);
    var pts = rows.map(function (r, i) {
      var x = padL + step * i;
      var y = top + (1 - (r.amount / maxAmt)) * (plotBottom - top);
      return { r: r, x: x, y: y, cur: i === rows.length - 1 };
    });
    var lineD = pts.map(function (p, i) { return (i ? 'L' : 'M') + p.x.toFixed(1) + ' ' + p.y.toFixed(1); }).join(' ');
    var areaD = lineD + ' L' + pts[pts.length - 1].x.toFixed(1) + ' ' + plotBottom + ' L' + pts[0].x.toFixed(1) + ' ' + plotBottom + ' Z';
    var cur = pts[pts.length - 1];
    var h = '<div class="row small muted mb8"><span>월별 태그 지출 합계 (최근 6개월)</span></div>';
    h += '<div class="tag-trend-chart"><svg class="tag-trend-svg" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="월별 태그 지출 추이 꺾은선 차트">';
    h += '<defs><linearGradient id="tagTrendGrad" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#0f766e" stop-opacity="0.28"/><stop offset="100%" stop-color="#0f766e" stop-opacity="0.02"/></linearGradient></defs>';
    // 이번 달 연초록 세로 강조 기둥
    h += '<rect class="tag-trend-cur-col" x="' + (cur.x - 17).toFixed(1) + '" y="6" width="34" height="' + (plotBottom - 2) + '" rx="10" fill="#d1fae5"/>';
    h += '<line x1="' + padL + '" y1="' + plotBottom + '" x2="' + (W - padR) + '" y2="' + plotBottom + '" stroke="#e7e2d7" stroke-width="1"/>';
    h += '<path d="' + areaD + '" fill="url(#tagTrendGrad)"/>';
    h += '<path d="' + lineD + '" fill="none" stroke="#0f766e" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round"/>';
    pts.forEach(function (p) {
      var lbl = fmtShort(p.r.amount);
      var pw = Math.max(34, lbl.length * 6.4 + 12);
      var px = Math.min(W - pw / 2 - 3, Math.max(pw / 2 + 3, p.x));
      var py = Math.max(2, p.y - 25);
      h += '<g class="tag-trend-point-wrap" data-month="' + p.r.mk + '" data-amount="' + p.r.amount + '" data-count="' + p.r.count + '">';
      h += '<circle class="tag-trend-point' + (p.cur ? ' cur' : '') + '" cx="' + p.x.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + (p.cur ? 4.6 : 3.6) + '"/>';
      h += '<rect class="tag-trend-pill-box" x="' + (px - pw / 2).toFixed(1) + '" y="' + py.toFixed(1) + '" width="' + pw.toFixed(1) + '" height="17" rx="8.5"/>';
      h += '<text class="tag-trend-pill-txt" x="' + px.toFixed(1) + '" y="' + (py + 11.8).toFixed(1) + '" text-anchor="middle">' + esc(lbl) + '</text>';
      h += '</g>';
      h += '<text class="tag-trend-lbl' + (p.cur ? ' tag-trend-cur-lbl' : '') + '" x="' + p.x.toFixed(1) + '" y="' + (H - 12) + '" text-anchor="middle">' + Number(p.r.mk.slice(5, 7)) + '월</text>';
    });
    h += '</svg></div>';
    return h;
  }
  // 카드별 리포트: 태그 유무와 무관하게 ‘카드가 지정된 지출(cardId 또는 직접입력 카드명)’ 전체를 카드별로 집계
  function txnCardText(t) {
    if (!t) return '';
    if (t.cardText) return String(t.cardText).trim();
    var ct = cardTextMap();
    return ct && ct[t.id] ? String(ct[t.id]).trim() : '';
  }
  function cardGroupOfTxn(t) {
    if (!t || t.kind !== 'expense') return null;
    if (t.cardId) {
      var c = cardById(t.cardId);
      return { key: 'card:' + t.cardId, name: (c && c.name) ? c.name : '알 수 없는 카드', color: (c && c.color) ? c.color : '#64748b' };
    }
    var txt = txnCardText(t);
    if (txt) return { key: 'text:' + txt, name: txt, color: '#64748b' };
    return null;
  }
  function cardReportRows(list) {
    var map = {};
    list.forEach(function (t) {
      var g = cardGroupOfTxn(t);
      if (!g) return;
      if (!map[g.key]) map[g.key] = { key: g.key, name: g.name, color: g.color, amount: 0, count: 0 };
      map[g.key].amount += Number(t.amount) || 0;
      map[g.key].count += 1;
    });
    return Object.keys(map).map(function (k) { return map[k]; })
      .sort(function (a, b) { return b.amount - a.amount || b.count - a.count || (a.name < b.name ? -1 : a.name > b.name ? 1 : 0); });
  }
  function tagReportPeriodTxt(report) {
    var period = (report && report.period) || 'month';
    var rr = tagReportRange(period);
    if (period === 'all') return '전체 기간';
    return (TAG_PERIOD_LABEL[period] || TAG_PERIOD_LABEL.month) + ' · ' + rangeLabel(rr);
  }
  // 보고서의 지출 합계와 섞지 않고 저축(kind='transfer')만 따로 합산해 표시하기 위한 헬퍼
  function savingsSumOfList(list) {
    var s = 0;
    (list || []).forEach(function (t) { if (t && t.kind === 'transfer') s += Number(t.amount) || 0; });
    return s;
  }
  function savingsReportNoteHtml(list) {
    var sv = savingsSumOfList(list);
    return sv > 0 ? ' · <span class="sav">저축 ' + fmtWon(sv) + ' (지출과 별도)</span>' : '';
  }
  function tagCardBody(list, report, groupId) {
    var rows = cardReportRows(list);
    var rf = ((report && report.tags) || []).filter(Boolean);
    var tagNote = rf.length ? ' · 태그 #' + rf.join(' #') : '';
    if (!rows.length) return '<div class="empty">' + (rf.length ? '선택한 태그 필터에 해당하는 카드 지출이 없어요.' : '카드로 결제한 지출이 없어요.') + '</div>';
    var maxAmt = rows[0].amount || 1;
    var grpAttr = esc(groupId || '');
    var rpAttr = esc((report && report.id) || '');
    var h = '<div class="row small muted mb8"><span>카드별 지출 · ' + esc(tagReportPeriodTxt(report)) + esc(tagNote) + savingsReportNoteHtml(list) + '</span></div>';
    rows.forEach(function (r) {
      h += '<button type="button" class="bar-row card-report-row" data-action="card-drill" data-group="' + grpAttr + '" data-report="' + rpAttr + '" data-card-key="' + esc(r.key) + '" data-card-name="' + esc(r.name) + '" data-drill-label="' + esc(r.name) + '" aria-label="' + esc(r.name) + ' 내역 보기" title="' + esc(r.name) + ' 내역 보기">' +
        '<span class="ellipsis">' + esc(r.name) + '</span>' +
        '<span class="bar-track"><span class="bar-fill" style="width:' + (r.amount / maxAmt * 100).toFixed(1) + '%;background:' + r.color + '"></span></span>' +
        '<span class="num right nowrap"><b>' + fmtWon(r.amount) + '</b> <span class="muted small">' + r.count + '건</span></span></button>';
    });
    return h;
  }

  function isCardTagTxn(t) {
    return (t.tags || []).some(function (tg) { return /카드/.test(String(tg)); });
  }
  function tagCategoryRows(list, report) {
    var catMap = {};
    list.forEach(function (t) {
      if (t.kind !== 'expense') return;
      if (report && report.excludeCardTag && isCardTagTxn(t)) return;
      var c = catById(t.categoryId);
      var parent = c ? c.parent : '미분류';
      var name = c ? c.name : '분류 없음';
      var key = t.categoryId ? ('cat:' + t.categoryId) : ('none:' + parent + ':' + name);
      if (!catMap[key]) catMap[key] = { key: key, parent: parent, name: name, amount: 0, count: 0 };
      catMap[key].amount += t.amount;
      catMap[key].count += 1;
    });
    return Object.keys(catMap).map(function (k) { return catMap[k]; })
      .sort(function (a, b) { return b.amount - a.amount || b.count - a.count; });
  }
  function tagCategoryBody(list, report, groupId) {
    var rows = tagCategoryRows(list, report);
    if (!rows.length) return '<div class="empty">이 기간에 분류별 지출 내역이 없어요.</div>';
    var periodTxt = tagReportPeriodTxt(report);
    var excludedNote = (report && report.excludeCardTag) ? ' · 카드 태그 제외' : '';
    var total = rows.reduce(function (s, r) { return s + r.amount; }, 0);
    var totalCount = rows.reduce(function (s, r) { return s + r.count; }, 0);
    var byParent = {};
    rows.forEach(function (r) {
      if (!byParent[r.parent]) byParent[r.parent] = { parent: r.parent, amount: 0, count: 0 };
      byParent[r.parent].amount += r.amount;
      byParent[r.parent].count += r.count;
    });
    var parents = Object.keys(byParent).map(function (k) { return byParent[k]; })
      .sort(function (a, b) { return b.amount - a.amount; });
    parents.forEach(function (g, i) { g.color = PALETTE[i % PALETTE.length]; });
    var parentColor = {};
    parents.forEach(function (g) { parentColor[g.parent] = g.color; });
    var maxGroup = parents[0].amount || 1;
    var maxCat = rows[0].amount || 1;
    var h = '<div class="row small muted mb8"><span>분류별 지출 · ' + esc(periodTxt) + esc(excludedNote) + savingsReportNoteHtml(list) + '</span></div>';
    h += '<div class="cat-report-total">' +
      '<div class="crt-main"><span class="crt-l">총 지출</span><span class="crt-v">' + fmtWon(total) + '</span></div>' +
      '<span class="crt-s">' + totalCount + '건 · 대분류 ' + parents.length + '개 · 소분류 ' + rows.length + '개</span>' +
    '</div>';
    var grpAttr = esc(groupId || '');
    var rpAttr = esc((report && report.id) || '');
    h += '<div class="cat-group-bars">';
    parents.forEach(function (g) {
      var pct = total > 0 ? round1(g.amount / total * 100) : 0;
      h += '<button type="button" class="cat-group-row" data-action="cat-drill-parent" data-group="' + grpAttr + '" data-report="' + rpAttr + '" data-parent="' + esc(g.parent) + '" data-drill-label="' + esc(g.parent) + '" aria-label="' + esc(g.parent) + ' 내역 보기" title="' + esc(g.parent) + ' 내역 보기">' +
        '<span class="cgr-name">' + esc((PARENT_EMOJI[g.parent] || '📌') + ' ' + g.parent) + '</span>' +
        '<span class="cgr-track"><span class="cgr-fill" style="width:' + (g.amount / maxGroup * 100).toFixed(1) + '%;background:' + g.color + '"></span></span>' +
        '<span class="cgr-val">' + fmtWon(g.amount) + ' <span class="muted">' + pct + '%</span></span>' +
      '</button>';
    });
    h += '</div>';
    h += '<div class="cat-card-list">';
    rows.forEach(function (r) {
      var pct = total > 0 ? round1(r.amount / total * 100) : 0;
      var col = parentColor[r.parent] || '#0f766e';
      var emoji = PARENT_EMOJI[r.parent] || '📌';
      h += '<button type="button" class="cat-report-card" data-action="cat-drill-cat" data-group="' + grpAttr + '" data-report="' + rpAttr + '" data-parent="' + esc(r.parent) + '" data-cat="' + esc(r.name) + '" data-key="' + esc(r.key) + '" data-drill-label="' + esc(r.parent + ' · ' + r.name) + '" aria-label="' + esc(r.parent + ' · ' + r.name) + ' 내역 보기" title="' + esc(r.parent + ' · ' + r.name) + ' 내역 보기">' +
        '<span class="crc-ic" style="border-color:' + col + ';background:' + col + '14">' + emoji + '</span>' +
        '<b class="crc-name">' + esc(r.parent + ' · ' + r.name) + '</b>' +
        '<span class="crc-right">' +
          '<b class="crc-amount">' + fmtWon(r.amount) + '</b>' +
          '<span class="crc-sub"><span class="crc-pct">' + pct + '%</span><span class="crc-sep">·</span><span class="crc-meta">' + r.count + '건</span></span>' +
        '</span>' +
        '<span class="crc-bar"><span class="bar-fill crc-fill" style="width:' + (r.amount / maxCat * 100).toFixed(1) + '%;background:' + col + '"></span></span>' +
      '</button>';
    });
    h += '</div>';
    // 최근 6개월 분류 지출 추이 (월별 합계)
    var months6 = [];
    for (var i = 5; i >= 0; i--) months6.push(addMonths(ui.month, -i));
    var rf = (report && report.tags || []).filter(Boolean);
    var trend = months6.map(function (mk) {
      var r6 = periodRange(mk), sum = 0, cnt = 0;
      store.transactions.forEach(function (t) {
        if (!bookTxnMatch(t, ui.bookId) || t.kind !== 'expense' || t.date < r6.from || t.date > r6.to) return;
        if (rf.length && !(t.tags || []).some(function (x) { return rf.indexOf(x) >= 0; })) return;
        if (report && report.excludeCardTag && isCardTagTxn(t)) return;
        sum += t.amount; cnt += 1;
      });
      return { mk: mk, amount: sum, count: cnt };
    });
    if (trend.some(function (r) { return r.amount > 0; })) {
      var maxTrend = Math.max.apply(null, trend.map(function (r) { return r.amount; }).concat([1]));
      h += '<div class="cat-trend"><div class="row small muted"><span>월별 분류 지출 합계 (최근 6개월)</span></div><div class="cat-trend-cols">';
      trend.forEach(function (r, idx) {
        var isCur = idx === trend.length - 1;
        var bh = r.amount > 0 ? Math.max(4, Math.round(r.amount / maxTrend * 100)) : 0;
        h += '<div class="cat-trend-col' + (isCur ? ' cur' : '') + '" data-month="' + r.mk + '" data-amount="' + r.amount + '">' +
          '<span class="cat-trend-amt">' + (r.amount > 0 ? esc(fmtShort(r.amount)) : '—') + '</span>' +
          '<span class="cat-trend-barwrap"><span class="cat-trend-bar" style="height:' + bh + '%"></span></span>' +
          '<span class="cat-trend-m">' + Number(r.mk.slice(5, 7)) + '월</span>' +
        '</div>';
      });
      h += '</div></div>';
    }
    return h;
  }

  // ===========================================================================
  // 15-A. 보고서 → 분류별 추이(category_trend): 월별 합계·건수·전월 대비·가로 막대·월별 상세
  // ===========================================================================
  function catTrendFilterParents() {
    var list = (store.categories || []).filter(function (c) {
      return c && c.active !== false && c.kind !== 'income' && c.parent;
    });
    return categoryParentOrder(list);
  }
  function catTrendFilterOptions() {
    var out = [['', '전체 분류']];
    catTrendFilterParents().forEach(function (p) {
      var em = PARENT_EMOJI[p] || '📌';
      out.push(['g:' + p, em + ' ' + p + ' 전체']);
      (store.categories || []).filter(function (c) { return c && c.active !== false && c.kind !== 'income' && c.parent === p; })
        .sort(categorySortCmp)
        .forEach(function (c) { out.push(['c:' + c.id, em + ' ' + p + ' · ' + c.name]); });
    });
    return out;
  }
  function catTrendFilterLabel(report) {
    if (!report) return '';
    if (report.categoryId) {
      var c = catById(report.categoryId);
      if (c) return (c.parent || '미분류') + ' · ' + c.name;
      if (report.categoryName) return report.categoryName;
      if (report.categoryGroup) return report.categoryGroup;
      return '선택한 분류';
    }
    if (report.categoryGroup) return report.categoryGroup + ' 전체';
    return '';
  }
  function catTrendMatchTxn(t, report) {
    if (!report) return true;
    if (report.categoryId) return t.categoryId === report.categoryId;
    if (report.categoryGroup) {
      var c = catById(t.categoryId);
      return (c ? (c.parent || '미분류') : '미분류') === report.categoryGroup;
    }
    return true;
  }
  function catTrendBaseList(report) {
    var period = (report && report.period) || 'month';
    // 기간이 '이번 달'이어도 월별 추이는 기준월 포함 최근 6개월을 보여 주므로 6개월 범위에서 내역을 모은다.
    var rangeReport = (period === 'month' && report) ? Object.assign({}, report, { period: '6m' }) : report;
    var list = tagReportList(rangeReport);
    return list.filter(function (t) {
      if (t.kind !== 'expense') return false;
      if (report && report.excludeCardTag && isCardTagTxn(t)) return false;
      if (!catTrendMatchTxn(t, report)) return false;
      return true;
    });
  }
  function catTrendMonths(report, baseList) {
    var period = (report && report.period) || 'month';
    var base = ui.month;
    var out = [];
    if (period === 'all') {
      var minMk = '';
      (baseList || []).forEach(function (t) {
        var mk = String(t.date || '').slice(0, 7);
        if (!/^\d{4}-\d{2}$/.test(mk) || mk > base) return;
        if (!minMk || mk < minMk) minMk = mk;
      });
      if (!minMk) minMk = addMonths(base, -5);
      var cur = minMk, guard = 0;
      while (cur <= base && guard < 120) { out.push(cur); cur = addMonths(cur, 1); guard += 1; }
      if (!out.length) out.push(base);
      return out;
    }
    var n = period === '3m' ? 3 : (period === '12m' ? 12 : 6);
    for (var i = n - 1; i >= 0; i--) out.push(addMonths(base, -i));
    return out;
  }
  function catTrendMonthRows(report) {
    var baseList = catTrendBaseList(report);
    var months = catTrendMonths(report, baseList);
    var rows = months.map(function (mk) {
      var rr = periodRange(mk);
      var amount = 0, count = 0;
      baseList.forEach(function (t) {
        if (t.date < rr.from || t.date > rr.to) return;
        amount += Number(t.amount) || 0;
        count += 1;
      });
      return { mk: mk, amount: amount, count: count };
    });
    return { baseList: baseList, rows: rows };
  }
  function catTrendDelta(rows, idx) {
    if (idx <= 0) return null;
    var cur = rows[idx].amount, prev = rows[idx - 1].amount;
    if (prev === 0 && cur === 0) return null;
    if (prev === 0) return { dir: 'up', text: '▲ ' + fmtWon(cur) + ' (신규)' };
    if (cur === 0) return { dir: 'down', text: '▼ ' + fmtWon(prev) };
    var diff = cur - prev;
    if (diff === 0) return { dir: 'flat', text: '0원 (0%)' };
    var pct = Math.round(Math.abs(diff) / prev * 100);
    return { dir: diff > 0 ? 'up' : 'down', text: (diff > 0 ? '▲ ' : '▼ ') + fmtWon(Math.abs(diff)) + ' (' + pct + '%)' };
  }
  function catTrendMonthTitle(mk) {
    var p = String(mk || '').split('-');
    return p[0] + '년 ' + Number(p[1]) + '월';
  }
  function categoryTrendDrillHtml(report, groupId, mk) {
    var rr = periodRange(mk);
    var list = catTrendBaseList(report).filter(function (t) { return t.date >= rr.from && t.date <= rr.to; })
      .sort(catDrillSortDesc);
    var total = list.reduce(function (s, t) { return s + (Number(t.amount) || 0); }, 0);
    var agg = {};
    list.forEach(function (t) {
      var c = catById(t.categoryId);
      var parent = c ? (c.parent || '미분류') : '미분류';
      var name = c ? c.name : '분류 없음';
      var key = t.categoryId ? ('cat:' + t.categoryId) : ('none:' + parent + ':' + name);
      if (!agg[key]) agg[key] = { key: key, parent: parent, name: name, amount: 0, count: 0 };
      agg[key].amount += Number(t.amount) || 0;
      agg[key].count += 1;
    });
    var cats = Object.keys(agg).map(function (k) { return agg[k]; })
      .sort(function (a, b) { return b.amount - a.amount || b.count - a.count; });
    var maxCat = cats.length ? (cats[0].amount || 1) : 1;
    var parentColor = {};
    cats.forEach(function (r) {
      if (!parentColor[r.parent]) parentColor[r.parent] = PALETTE[Object.keys(parentColor).length % PALETTE.length];
    });
    var filterTxt = catTrendFilterLabel(report);
    var h = '<div class="ct-drill" id="catTrendDrillPanel" data-month="' + esc(mk) + '">' +
      '<div class="ctd-head">' +
        '<div class="ctd-title"><b>' + esc(catTrendMonthTitle(mk)) + '</b> <span class="muted small">' + list.length + '건 · 합계 ' + fmtWon(total) + (filterTxt ? ' · ' + esc(filterTxt) : '') + '</span></div>' +
        '<button type="button" class="btn xs" data-action="cat-trend-drill-close">닫기</button>' +
      '</div>';
    if (!list.length) {
      h += '<div class="empty">이 달에 해당하는 지출 내역이 없어요.</div></div>';
      return h;
    }
    h += '<div class="ctd-cats">';
    cats.forEach(function (r) {
      var col = parentColor[r.parent] || '#0f766e';
      h += '<div class="ctd-cat" data-key="' + esc(r.key) + '">' +
        '<span class="ctd-cat-name">' + esc((PARENT_EMOJI[r.parent] || '📌') + ' ' + r.parent + ' · ' + r.name) + '</span>' +
        '<span class="ctd-cat-val">' + fmtWon(r.amount) + ' <span class="muted">' + r.count + '건</span></span>' +
        '<span class="bar-track ctd-cat-track"><span class="bar-fill" style="width:' + (r.amount / maxCat * 100).toFixed(1) + '%;background:' + col + '"></span></span>' +
      '</div>';
    });
    h += '</div>';
    h += '<div class="tx-list ctd-tx-list">' + list.slice(0, 40).map(function (t) { return txItemHtml(t, { showDate: true, showBook: isAllBooks(ui.bookId) }); }).join('') + '</div>' +
      (list.length > 40 ? '<p class="note mt4">최근 40건만 표시합니다 (전체 ' + list.length + '건).</p>' : '');
    h += '</div>';
    return h;
  }
  function catTrendChartTextWidth(txt, fs) {
    var w = 0;
    String(txt || '').split('').forEach(function (ch) {
      if (ch >= '0' && ch <= '9') w += fs * 0.58;
      else if (ch === '.' || ch === ',') w += fs * 0.3;
      else w += fs * 0.95;
    });
    return w;
  }
  function catTrendDeltaShort(rows, idx) {
    if (idx <= 0) return null;
    var cur = rows[idx].amount, prev = rows[idx - 1].amount;
    if (prev === 0 && cur === 0) return null;
    if (prev === 0) return { dir: 'up', text: '▲신규' };
    if (cur === 0) return { dir: 'down', text: '▼100%' };
    var diff = cur - prev;
    if (diff === 0) return { dir: 'flat', text: '0%' };
    var pct = Math.round(Math.abs(diff) / prev * 100);
    if (pct === 0) return { dir: diff > 0 ? 'up' : 'down', text: (diff > 0 ? '▲' : '▼') + fmtShort(Math.abs(diff)) };
    return { dir: diff > 0 ? 'up' : 'down', text: (diff > 0 ? '▲' : '▼') + pct + '%' };
  }
  function catTrendChartHtml(rows, report, groupId, selMk) {
    if (!rows || !rows.length) return '';
    var n = rows.length;
    var maxAmt = Math.max.apply(null, rows.map(function (r) { return r.amount; }).concat([1]));
    var colW = n <= 3 ? 74 : (n <= 6 ? 58 : (n <= 12 ? 46 : 40));
    // 컴팩트 높이 — 기존 200px의 약 1/3 수준(전체 116px · 막대 영역 52px)
    var padL = 8, padR = 8, padT = 24, padB = 40;
    var W = padL + padR + colW * n;
    var H = 116;
    var plotTop = padT, plotBottom = H - padB, plotH = plotBottom - plotTop;
    var bw = Math.min(22, Math.max(12, Math.round(colW * 0.46)));
    var fs = n <= 6 ? 9.2 : (n <= 12 ? 8.6 : 8.0);
    var pillH = 14;
    var manyCls = n > 12 ? ' ct-chart-xl' : (n > 6 ? ' ct-chart-many' : '');
    var grpAttr = esc(groupId || '');
    var rpAttr = esc((report && report.id) || '');
    var pts = rows.map(function (r, i) {
      var cx = padL + colW * (i + 0.5);
      var ratio = maxAmt > 0 ? Math.max(0, r.amount) / maxAmt : 0;
      var y = r.amount > 0 ? plotBottom - Math.max(3, ratio * plotH) : plotBottom;
      return { r: r, i: i, cx: cx, y: y, isCur: r.mk === ui.month, isZero: r.amount <= 0 };
    });
    var lineD = pts.map(function (p, i) { return (i ? 'L' : 'M') + p.cx.toFixed(1) + ' ' + p.y.toFixed(1); }).join(' ');
    var h = '<div class="row small muted ct-chart-cap"><span>월별 지출 추이 그래프</span><span class="ct-chart-hint">· 막대를 탭하면 월별 상세</span></div>';
    var scroll = n > 6;
    h += scroll ? '<div class="ct-chart-scroll"><div class="ct-chart-inner" style="width:' + W + 'px">' : '<div class="ct-chart-wrap">';
    h += '<svg class="ct-chart-svg ct-chart' + manyCls + '" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="xMidYMid meet" role="img" aria-label="' + esc('월별 지출 추이 막대·선 그래프 (' + n + '개월)') + '">';
    // 이번 달 · 선택한 달 세로 강조 배경
    pts.forEach(function (p) {
      if (p.isCur) h += '<rect class="ct-chart-cur-col" x="' + (p.cx - colW / 2 + 2).toFixed(1) + '" y="3" width="' + (colW - 4).toFixed(1) + '" height="' + (plotBottom - 3) + '" rx="8"/>';
    });
    pts.forEach(function (p) {
      if (selMk && p.r.mk === selMk) h += '<rect class="ct-chart-sel-col" x="' + (p.cx - colW / 2 + 2).toFixed(1) + '" y="3" width="' + (colW - 4).toFixed(1) + '" height="' + (plotBottom - 3) + '" rx="8"/>';
    });
    // 기준선·보조선
    h += '<line class="ct-chart-grid dash" x1="' + padL + '" y1="' + plotTop + '" x2="' + (W - padR) + '" y2="' + plotTop + '"/>';
    h += '<line class="ct-chart-grid dash" x1="' + padL + '" y1="' + (plotTop + plotH / 2).toFixed(1) + '" x2="' + (W - padR) + '" y2="' + (plotTop + plotH / 2).toFixed(1) + '"/>';
    h += '<line class="ct-chart-grid" x1="' + padL + '" y1="' + plotBottom + '" x2="' + (W - padR) + '" y2="' + plotBottom + '"/>';
    if (pts.length > 1) h += '<path class="ct-chart-line" d="' + lineD + '"/>';
    pts.forEach(function (p) {
      var r = p.r, isZero = p.isZero, sel = !!selMk && r.mk === selMk;
      var cls = 'ct-chart-col' + (p.isCur ? ' cur' : '') + (sel ? ' sel' : '') + (isZero ? ' zero' : '');
      var dFull = catTrendDelta(rows, p.i);
      var dShort = catTrendDeltaShort(rows, p.i);
      var attrs = ' class="' + cls + '" data-month="' + esc(r.mk) + '" data-amount="' + r.amount + '" data-count="' + r.count + '"';
      if (!isZero) attrs += ' data-action="cat-trend-drill" data-group="' + grpAttr + '" data-report="' + rpAttr + '" aria-expanded="' + (sel ? 'true' : 'false') + '" aria-label="' + esc(catTrendMonthTitle(r.mk) + ' ' + fmtWon(r.amount) + (dFull ? ' · 전월 대비 ' + dFull.text : '') + ' 자세히 보기') + '"';
      h += '<g' + attrs + '>';
      if (!isZero) h += '<rect class="ct-chart-hit" x="' + (p.cx - colW / 2).toFixed(1) + '" y="0" width="' + colW + '" height="' + H + '" fill="transparent"/>';
      if (!isZero) {
        var bh = plotBottom - p.y;
        h += '<rect class="ct-chart-bar" x="' + (p.cx - bw / 2).toFixed(1) + '" y="' + p.y.toFixed(1) + '" width="' + bw + '" height="' + bh.toFixed(1) + '" rx="4"/>';
      }
      if (isZero) h += '<circle class="ct-chart-point zero" cx="' + p.cx.toFixed(1) + '" cy="' + plotBottom + '" r="2"/>';
      else h += '<circle class="ct-chart-point' + (p.isCur ? ' cur' : '') + '" cx="' + p.cx.toFixed(1) + '" cy="' + p.y.toFixed(1) + '" r="' + (p.isCur ? 3.6 : 3.0) + '"/>';
      if (!isZero) {
        var lbl = fmtShort(r.amount);
        var pw = Math.max(22, Math.ceil(catTrendChartTextWidth(lbl, fs) + 8));
        var px = Math.min(W - pw / 2 - 1, Math.max(pw / 2 + 1, p.cx));
        var py = Math.max(1.5, p.y - 20);
        h += '<rect class="ct-chart-pill" x="' + (px - pw / 2).toFixed(1) + '" y="' + py.toFixed(1) + '" width="' + pw.toFixed(1) + '" height="' + pillH + '" rx="7"/>';
        h += '<text class="ct-chart-val" x="' + px.toFixed(1) + '" y="' + (py + 10.5).toFixed(1) + '" text-anchor="middle">' + esc(lbl) + '</text>';
      }
      h += '<text class="ct-chart-lbl' + (p.isCur ? ' cur' : '') + '" x="' + p.cx.toFixed(1) + '" y="' + (plotBottom + 14) + '" text-anchor="middle">' + Number(r.mk.slice(5, 7)) + '월</text>';
      if (dShort) h += '<text class="ct-chart-delta ' + dShort.dir + '" x="' + p.cx.toFixed(1) + '" y="' + (plotBottom + 26) + '" text-anchor="middle">' + esc(dShort.text) + '</text>';
      h += '</g>';
    });
    h += '</svg></div>' + (scroll ? '</div>' : '');
    return h;
  }
  function categoryTrendBody(list, report, groupId) {
    var period = (report && report.period) || 'month';
    var built = catTrendMonthRows(report);
    var rows = built.rows;
    var filterTxt = catTrendFilterLabel(report);
    var excludedNote = (report && report.excludeCardTag) ? ' · 카드 태그 제외' : '';
    var rf = (report && report.tags || []).filter(Boolean);
    var tagNote = rf.length ? ' · 태그 #' + rf.join(' #') : '';
    var periodTxt = period === 'all' ? ('전체 기간 · ' + rows.length + '개월') : (period === 'month' ? '최근 6개월(이번 달 포함)' : (TAG_PERIOD_LABEL[period] || TAG_PERIOD_LABEL.month));
    var metaTxt = '분류별 월별 지출 추이 · ' + periodTxt + (filterTxt ? ' · ' + filterTxt : '') + excludedNote + tagNote;
    if (!rows.some(function (r) { return r.amount > 0; })) {
      return '<div class="row small muted mb8 ct-meta"><span>' + esc(metaTxt) + '</span></div>' +
        '<div class="empty">이 기간에 ' + (filterTxt ? esc(filterTxt) + ' ' : '') + '지출 내역이 없어요.</div>';
    }
    var total = rows.reduce(function (s, r) { return s + r.amount; }, 0);
    var totalCount = rows.reduce(function (s, r) { return s + r.count; }, 0);
    var activeMonths = rows.filter(function (r) { return r.amount > 0; }).length;
    var avg = activeMonths ? Math.round(total / activeMonths) : 0;
    var drill = ui.catTrendDrill;
    var drillMk = (drill && drill.groupId === groupId && drill.reportId === (report && report.id)) ? drill.month : '';
    var h = '<div class="row small muted mb8 ct-meta"><span>' + esc(metaTxt) + '</span></div>';
    h += '<div class="cat-report-total ct-summary">' +
      '<div class="crt-main"><span class="crt-l">기간 합계</span><span class="crt-v">' + fmtWon(total) + '</span></div>' +
      '<span class="crt-s">' + totalCount + '건 · 월평균 ' + fmtWon(avg) + '</span>' +
    '</div>';
    h += catTrendChartHtml(rows, report, groupId, drillMk);
    if (drillMk) h += categoryTrendDrillHtml(report, groupId, drillMk);
    return h;
  }

  // ===========================================================================
  // 15-B. 보고서 → 분류별 내역 팝업 (대분류 막대 · 소분류 카드 탭)
  // ===========================================================================
  function findTagReport(groupId, reportId) {
    var cfg = tagReportsConfig();
    var g = (cfg.groups || []).filter(function (x) { return x && x.id === groupId; })[0] || null;
    if (!g) return null;
    var rp = (g.reports || []).filter(function (x) { return x && x.id === reportId; })[0] || null;
    return rp ? { group: g, report: rp } : null;
  }
  function catDrillBaseRows(report) {
    var list = tagReportList(report);
    var out = [];
    list.forEach(function (t) {
      if (t.kind !== 'expense') return;
      if (report && report.excludeCardTag && isCardTagTxn(t)) return;
      var c = catById(t.categoryId);
      var parent = c ? c.parent : '미분류';
      var name = c ? c.name : '분류 없음';
      var key = t.categoryId ? ('cat:' + t.categoryId) : ('none:' + parent + ':' + name);
      out.push({ t: t, parent: parent, name: name, key: key });
    });
    return out;
  }
  function cardDrillBaseRows(report) {
    var list = tagReportList(report);
    var out = [];
    list.forEach(function (t) {
      var g = cardGroupOfTxn(t);
      if (!g) return;
      out.push({ t: t, key: g.key, name: g.name });
    });
    return out;
  }
  function catDrillSortDesc(a, b) {
    if (a.date !== b.date) return a.date < b.date ? 1 : -1;
    var ta = a.time || '', tb = b.time || '';
    if (ta !== tb) {
      if (!ta) return 1;
      if (!tb) return -1;
      return ta < tb ? 1 : -1;
    }
    var ca = a.createdAt || '', cb = b.createdAt || '';
    if (ca !== cb) return ca < cb ? 1 : -1;
    return 0;
  }
  function cardTabDrillData(drill) {
    // 카드 탭 → 카드 클릭: 카드 실적 집계와 동일한 기준(전체 가계부 합산 · 지출 · 해당 카드 · 카드 실적 기간 · 현재 표시 월)
    var c = cardById(drill.cardId);
    if (!c) return null;
    var mk = drill.month || ui.month;
    var r = cardPerfRangeForMonth(c, mk);
    var txns = store.transactions.filter(function (t) {
      return t.kind === 'expense' && t.cardId === c.id && t.date >= r.from && t.date <= r.to;
    }).sort(catDrillSortDesc);
    var total = txns.reduce(function (s, t) { return s + (Number(t.amount) || 0); }, 0);
    return { cardTab: true, card: c, rows: txns, total: total, count: txns.length, range: r, month: mk,
      periodTxt: monthLabel(mk) + ' · ' + r.from + ' ~ ' + r.to + ' · 전체 가계부 합산' };
  }
  function catDrillData(drill) {
    if (!drill) return null;
    if (drill.cardTab) return cardTabDrillData(drill);
    var found = findTagReport(drill.groupId, drill.reportId);
    if (!found) return null;
    var report = found.report;
    var rows;
    if (drill.cardKey) {
      rows = cardDrillBaseRows(report).filter(function (r) { return r.key === drill.cardKey; });
    } else {
      rows = catDrillBaseRows(report).filter(function (r) {
        if (r.parent !== drill.parent) return false;
        if (drill.catKey) return r.key === drill.catKey;
        return true;
      });
    }
    var txns = rows.map(function (r) { return r.t; }).sort(catDrillSortDesc);
    var total = txns.reduce(function (s, t) { return s + (Number(t.amount) || 0); }, 0);
    return { group: found.group, report: report, rows: txns, total: total, count: txns.length, periodTxt: tagReportPeriodTxt(report) };
  }
  function catDrillTitle(drill) {
    if (drill.cardKey) return drill.cardName || '카드';
    return drill.catKey ? (drill.parent + ' · ' + (drill.catName || '')) : drill.parent;
  }
  function catDrillModalHtml(drill) {
    var d = catDrillData(drill);
    if (!d) return '';
    var isCardTab = !!drill.cardTab;
    var isCard = isCardTab || !!drill.cardKey;
    var title = isCardTab ? ((d.card && d.card.name) || drill.cardName || '카드') : catDrillTitle(drill);
    var emoji = isCard ? '💳' : (PARENT_EMOJI[drill.parent] || '📌');
    var excludedNote = (!isCard && d.report && d.report.excludeCardTag) ? ' · 카드 태그 제외' : '';
    var rf = isCardTab ? [] : ((d.report && d.report.tags) || []).filter(Boolean);
    var tagNote = rf.length ? ' · 태그 #' + rf.join(' #') : '';
    var attrs;
    if (isCardTab) {
      attrs = ' data-card-tab="1" data-card-id="' + esc(d.card.id) + '" data-card-name="' + esc(d.card.name || '') + '" data-month="' + esc(d.month) + '" data-period-from="' + esc(d.range.from) + '" data-period-to="' + esc(d.range.to) + '"';
    } else {
      attrs = ' data-group="' + esc(drill.groupId) + '" data-report="' + esc(drill.reportId) + '" data-parent="' + esc(drill.parent || '') + '"';
      if (isCard) attrs += ' data-card-key="' + esc(drill.cardKey) + '" data-card-name="' + esc(drill.cardName || '') + '"';
      else if (drill.catKey) attrs += ' data-cat-key="' + esc(drill.catKey) + '" data-cat="' + esc(drill.catName || '') + '"';
    }
    var h = '<div class="modal-backdrop cat-drill-backdrop" data-action="modal-close">' +
      '<div class="modal cat-drill-modal" id="catDrillModal" role="dialog" aria-modal="true" aria-label="' + esc(title) + ' 내역"' + attrs + ' data-drill-count="' + d.count + '" data-drill-total="' + d.total + '">' +
        modalHead(emoji + ' ' + title) +
        '<div class="tx-pull-hint"><span class="tph-ic">↓</span><span>아래로 당겨서 닫기</span></div>' +
        '<div class="cat-drill-summary">' +
          '<div class="cds-main"><span class="cds-count" id="catDrillCount">' + d.count + '건</span><span class="cds-total" id="catDrillTotal">합계 ' + fmtWon(d.total) + '</span></div>' +
          '<span class="cds-meta" id="catDrillMeta">' + esc(d.periodTxt + excludedNote + tagNote) + '</span>' +
        '</div>' +
        '<div class="cat-drill-list tx-list" id="catDrillList">';
    if (!d.rows.length) h += '<div class="empty">' + (isCard ? '이 카드에 해당하는 내역이 없어요.' : '이 분류에 해당하는 내역이 없어요.') + '</div>';
    else d.rows.forEach(function (t) { h += txItemHtml(t, { showDate: true, showBook: isAllBooks(ui.bookId) }); });
    h += '</div>';
    if (d.rows.length) h += '<p class="note mt8 cat-drill-note">내역을 탭하면 수정 · 삭제할 수 있어요.</p>';
    h += '</div></div>';
    return h;
  }
  function openCatDrill(drill) {
    if (!drill) return false;
    if (drill.cardTab) { if (!drill.cardId) return false; }
    else if (!drill.reportId || !(drill.parent || drill.cardKey)) return false;
    var next = { groupId: drill.groupId || '', reportId: drill.reportId || '', parent: drill.parent || '', catKey: drill.catKey || null, catName: drill.catName || null, cardKey: drill.cardKey || null, cardName: drill.cardName || null, cardTab: !!drill.cardTab, cardId: drill.cardId || null, month: drill.month || null };
    var html = catDrillModalHtml(next);
    if (!html) { toast(drill.cardTab ? '카드를 찾을 수 없습니다' : '리포트를 찾을 수 없습니다', 'err'); return false; }
    ui.catDrill = next;
    openModal(html);
    return true;
  }
  function reopenCatDrillIfAny() {
    if (!ui.catDrill) return false;
    var html = catDrillModalHtml(ui.catDrill);
    if (!html) { ui.catDrill = null; return false; }
    openModal(html);
    return true;
  }

  var TAG_REPORT_TABS = [['category', '분류별'], ['card', '카드별'], ['tag', '태그별']];
  function tagReportTabOf(rp) {
    var m = rp && rp.metric;
    if (m === 'category' || m === 'tag_category' || m === 'category_trend') return 'category';
    if (m === 'tag_card') return 'card';
    return 'tag';
  }
  function moveTagReport(groupId, reportId, dir) {
    var cfg = tagReportsConfig();
    var g = cfg.groups.filter(function (x) { return x.id === groupId; })[0];
    if (!g) return false;
    var tab = ui.tagReportTab || 'category';
    var bookIdM = ui.bookId;
    var visible = (g.reports || []).filter(function (rp) { return tagReportTabOf(rp) === tab && reportVisibleInBook(g, rp, bookIdM); });
    var vi = -1;
    for (var i = 0; i < visible.length; i++) { if (visible[i].id === reportId) { vi = i; break; } }
    var vj = vi + dir;
    if (vi < 0 || vj < 0 || vj >= visible.length) return false;
    var aId = visible[vi].id, bId = visible[vj].id;
    var ai = -1, bi = -1;
    (g.reports || []).forEach(function (rp, idx) { if (rp.id === aId) ai = idx; if (rp.id === bId) bi = idx; });
    if (ai < 0 || bi < 0) return false;
    var tmp = g.reports[ai]; g.reports[ai] = g.reports[bi]; g.reports[bi] = tmp;
    saveSettingsExtra();
    persist();
    return true;
  }

  function viewTags() {
    var cfg = tagReportsConfig();
    var bookId = ui.bookId;
    var sortedGroups = cfg.groups.slice().sort(function (a, b) { return (a.order || 0) - (b.order || 0); });
    var groups = sortedGroups.filter(function (g) { return groupVisibleInBook(g, bookId); });
    var hiddenEntries = hiddenReportEntries(sortedGroups, bookId);
    var PERIOD_LABEL = TAG_PERIOD_LABEL;
    var tab = ui.tagReportTab || 'category';
    var bookSub = isAllBooks(bookId) ? '통합 · 4개 가계부 합산' : bookName(bookId);
    var h = '<div class="card">' +
      '<div class="between wrap mb8"><h3>🏷️ 보고서 <span class="muted small report-book-sub">' + esc(bookSub) + '</span></h3>' +
      '<div class="row">' +
      (hiddenEntries.length ? '<button type="button" class="btn sm" data-action="tag-hidden-open" aria-label="숨긴 보고서 보기">숨긴 보고서 <span class="badge">' + hiddenEntries.length + '</span></button>' : '') +
      '<button type="button" class="btn sm' + (ui.tagReportEdit ? ' primary' : '') + '" data-action="tag-report-edit-toggle">' + (ui.tagReportEdit ? '순서 편집 중' : '순서 편집') + '</button>' +
      '<button type="button" class="btn sm primary" data-action="tag-group-add">＋ 그룹 추가</button></div></div>' +
      '<div class="report-tabbar"><div class="seg" role="tablist" aria-label="보고서 유형">' +
        TAG_REPORT_TABS.map(function (t) {
          return '<button type="button" class="' + (tab === t[0] ? 'active' : '') + '" role="tab" aria-selected="' + (tab === t[0] ? 'true' : 'false') + '" data-action="tag-report-tab" data-tab="' + t[0] + '">' + t[1] + '</button>';
        }).join('') +
      '</div></div>' +
    '</div>';
    if (!cfg.groups.length) h += '<div class="card"><div class="empty">보고서 그룹이 없어요. “＋ 그룹 추가”로 만들어 보세요.</div></div>';
    else if (!groups.length) {
      h += '<div class="card tag-empty-card" data-empty-book="' + esc(bookId) + '"><div class="empty">' +
        '<span class="big">📭</span>이 가계부(' + esc(bookName(bookId)) + ')에 표시할 보고서가 없어요.' +
        (hiddenEntries.length ? '<div class="small muted mt4">다른 가계부 전용 보고서 ' + hiddenEntries.length + '개는 숨겨져 있어요 · 삭제된 게 아니에요.</div>' : '') +
        '<div class="row mt8" style="justify-content:center;flex-wrap:wrap;gap:6px">' +
          (hiddenEntries.length ? '<button type="button" class="btn sm" data-action="tag-hidden-open">숨긴 보고서 보기</button>' : '') +
          '<button type="button" class="btn sm primary" data-action="tag-group-add">＋ 그룹 추가</button>' +
        '</div>' +
      '</div></div>';
    }
    groups.forEach(function (g) {
      var allReports = (g.reports || []);
      var gScope = bookScopeOf(g);
      var reports = allReports.filter(function (rp) { return tagReportTabOf(rp) === tab && reportVisibleInBook(g, rp, bookId); });
      var multi = reports.length > 1;
      h += '<div class="card tag-group-card" data-group-id="' + esc(g.id) + '"' + (gScope ? ' data-scope-book="' + esc(gScope) + '"' : '') + '>' +
        '<div class="tag-group-head">' +
          '<div class="tg-name">📁 ' + esc(g.name) + ' <span class="badge">' + reports.length + ' 리포트</span>' +
            (gScope ? ' <span class="badge blue book-scope-badge" data-scope-book="' + esc(gScope) + '">' + esc(bookName(gScope)) + ' 전용</span>' : '') +
          '</div>' +
          '<div class="row">' +
            '<button type="button" class="btn xs primary" data-action="tag-report-add" data-group="' + esc(g.id) + '">＋ 리포트 추가</button>' +
            '<button type="button" class="btn xs" data-action="tag-group-edit" data-id="' + esc(g.id) + '">그룹 편집</button>' +
            '<button type="button" class="btn xs danger" data-action="tag-group-del" data-id="' + esc(g.id) + '">그룹 삭제</button>' +
          '</div>' +
        '</div>';
      if (!reports.length) h += '<div class="tag-report-empty-note">이 유형(' + esc((TAG_REPORT_TABS.filter(function (t) { return t[0] === tab; })[0] || ['', ''])[1]) + ')의 보고서가 없어요.</div>';
      else {
        h += '<div class="report-carousel' + (multi ? '' : ' rc-single') + '" data-group-id="' + esc(g.id) + '" data-count="' + reports.length + '">';
        if (multi) {
          h += '<div class="rc-bar">' +
            '<div class="rc-chips" role="tablist" aria-label="리포트 선택">' +
              reports.map(function (rp, ri) {
                return '<button type="button" class="rc-chip' + (ri === 0 ? ' active' : '') + '" role="tab" aria-selected="' + (ri === 0 ? 'true' : 'false') + '" data-action="report-carousel-go" data-group="' + esc(g.id) + '" data-index="' + ri + '" data-report="' + esc(rp.id) + '">' + esc(rp.name || TAG_METRIC_LABEL[rp.metric] || '리포트') + '</button>';
              }).join('') +
            '</div>' +
            '<div class="rc-nav">' +
              '<button type="button" class="rc-arrow rc-prev" data-action="report-carousel-step" data-group="' + esc(g.id) + '" data-dir="-1" aria-label="이전 리포트" disabled>‹</button>' +
              '<span class="rc-pos" data-rc-pos>1 / ' + reports.length + '</span>' +
              '<button type="button" class="rc-arrow rc-next" data-action="report-carousel-step" data-group="' + esc(g.id) + '" data-dir="1" aria-label="다음 리포트">›</button>' +
            '</div>' +
          '</div>';
        }
        h += '<div class="rc-track" data-group-id="' + esc(g.id) + '" tabindex="0" aria-label="' + esc(g.name) + ' 리포트 카드 가로 넘겨보기">';
        reports.forEach(function (rp, ri) {
          var list = tagReportList(rp);
          list._reportTags = (rp.tags || []).filter(Boolean);
          var body = '';
          if (rp.metric === 'tag_trend') body = tagTrendBody(list);
          else if (rp.metric === 'tag_card') body = tagCardBody(list, rp, g.id);
          else if (rp.metric === 'category') body = tagCategoryBody(list, rp, g.id);
          else if (rp.metric === 'category_trend') body = categoryTrendBody(list, rp, g.id);
          else body = tagTotalBody(list, rp);
          var cfLabel = rp.metric === 'category_trend' ? catTrendFilterLabel(rp) : '';
          var rScope = gScope ? '' : bookScopeOf(rp);
          h += '<div class="tag-report-block" data-report-id="' + esc(rp.id) + '" data-metric="' + esc(rp.metric) + '"' + (rScope ? ' data-scope-book="' + esc(rScope) + '"' : '') + (rp.excludeCardTag ? ' data-exclude-card-tag="1"' : '') + (rp.metric === 'category_trend' && rp.categoryGroup ? ' data-category-group="' + esc(rp.categoryGroup) + '"' : '') + (rp.metric === 'category_trend' && rp.categoryId ? ' data-category-id="' + esc(rp.categoryId) + '"' : '') + '>' +
            '<div class="tag-report-head">' +
              '<div class="tr-name">' + esc(rp.name || TAG_METRIC_LABEL[rp.metric] || '리포트') +
                ' <span class="badge accent">' + esc(TAG_METRIC_LABEL[rp.metric] || rp.metric) + '</span>' +
                ' <span class="badge">' + esc(PERIOD_LABEL[rp.period || 'month'] || rp.period) + '</span>' +
                (rScope ? ' <span class="badge blue book-scope-badge" data-scope-book="' + esc(rScope) + '">' + esc(bookName(rScope)) + ' 전용</span>' : '') +
                (cfLabel ? ' <span class="badge blue ct-filter-badge">' + esc(cfLabel) + '</span>' : '') +
                ((rp.metric === 'category' || rp.metric === 'category_trend') && rp.excludeCardTag ? ' <span class="badge warn">카드 태그 제외</span>' : '') +
                ((rp.tags || []).length ? ' <span class="muted small">#' + esc(rp.tags.join(' #')) + '</span>' : '') +
              '</div>' +
              '<div class="row">' +
                (ui.tagReportEdit ? '<span class="tr-order-tools">' +
                  '<button type="button" class="btn xs tag-report-move-btn" data-action="tag-report-up" data-group="' + esc(g.id) + '" data-id="' + esc(rp.id) + '"' + (ri === 0 ? ' disabled' : '') + ' aria-label="위로">↑</button>' +
                  '<button type="button" class="btn xs tag-report-move-btn" data-action="tag-report-down" data-group="' + esc(g.id) + '" data-id="' + esc(rp.id) + '"' + (ri === reports.length - 1 ? ' disabled' : '') + ' aria-label="아래로">↓</button>' +
                '</span>' : '') +
                '<button type="button" class="btn xs" data-action="tag-report-edit" data-group="' + esc(g.id) + '" data-id="' + esc(rp.id) + '">편집</button>' +
                '<button type="button" class="btn xs danger" data-action="tag-report-del" data-group="' + esc(g.id) + '" data-id="' + esc(rp.id) + '">삭제</button>' +
              '</div>' +
            '</div>' + body +
          '</div>';
        });
        h += '</div>';
        if (multi) {
          h += '<div class="rc-dots" role="tablist" aria-label="리포트 페이지">' +
            reports.map(function (rp, ri) {
              return '<button type="button" class="rc-dot' + (ri === 0 ? ' active' : '') + '" data-action="report-carousel-go" data-group="' + esc(g.id) + '" data-index="' + ri + '" aria-label="' + (ri + 1) + '번째 리포트 ' + esc(rp.name || '') + '"' + (ri === 0 ? ' aria-current="true"' : '') + '></button>';
            }).join('') +
          '</div>';
        }
        h += '</div>';
      }
      h += '</div>';
    });
    return h;
  }

  // ---- 보고서 리포트 카드 가로 스와이프 캐러셀 ----
  //  주의: 스와이프(스크롤) 중에는 트랙 높이(style.height)를 절대 바꾸지 않는다.
  //  예전에는 scroll 이벤트마다 fitReportCarouselTrack 이 높이를 바꿔, 카드 높이가 다른 카드를 넘길 때
  //  중간 지점에서 레이아웃이 리플로우되어 모멘텀 스크롤이 끊기고 스냅 중간에 멈추는 현상이 있었다.
  //  인디케이터 갱신도 값이 실제로 달라질 때만 DOM 을 건드리고, 높이 동기화는 스크롤이 완전히 멈춘 뒤에만 한다.
  function reportCarouselPosMap() {
    if (!ui.reportCarouselPos || typeof ui.reportCarouselPos !== 'object') ui.reportCarouselPos = {};
    return ui.reportCarouselPos;
  }
  function reportCarouselOf(track) {
    return (track && track.closest) ? track.closest('.report-carousel') : null;
  }
  function reportCarouselSlideOffset(track, idx) {
    if (!track || !track.children || !track.children.length) return 0;
    var n = track.children.length;
    idx = Math.min(n - 1, Math.max(0, idx || 0));
    var tr = track.getBoundingClientRect();
    var sr = track.children[idx].getBoundingClientRect();
    var off = (sr.left - tr.left) + track.scrollLeft;
    var max = Math.max(0, track.scrollWidth - track.clientWidth);
    if (off < 0) off = 0;
    if (off > max) off = max;
    return off;
  }
  function reportCarouselIndex(track) {
    if (!track || !track.children || !track.children.length) return 0;
    var n = track.children.length, sl = track.scrollLeft, best = 0, bestD = Infinity;
    for (var i = 0; i < n; i++) {
      var d = Math.abs(sl - reportCarouselSlideOffset(track, i));
      if (d < bestD) { bestD = d; best = i; }
    }
    return best;
  }
  function fitReportCarouselTrack(track, idx) {
    if (!track || track._rcTouching) return;
    var slide = track.children[idx];
    if (!slide) return;
    var h = Math.ceil(slide.getBoundingClientRect().height || 0);
    if (h <= 0) return;
    var cur = parseFloat(track.style.height) || 0;
    if (Math.abs(cur - h) < 1) return; // 같은 높이면 스타일을 다시 쓰지 않음
    track.style.height = h + 'px';
  }
  function setReportCarouselIndicators(car, idx) {
    if (!car) return;
    var track = car.querySelector('.rc-track');
    var n = track ? track.children.length : 0;
    if (!n) return;
    idx = Math.min(n - 1, Math.max(0, idx));
    if (car.dataset.index !== String(idx)) car.dataset.index = String(idx);
    var gid = car.getAttribute('data-group-id') || '';
    reportCarouselPosMap()[gid] = idx;
    // 높이(style.height)는 여기서 바꾸지 않는다 — 스와이프 중 리플로우 방지(settleReportCarousel 에서 처리).
    var pos = car.querySelector('.rc-pos');
    if (pos) {
      var posTxt = (idx + 1) + ' / ' + n;
      if (pos.textContent !== posTxt) pos.textContent = posTxt;
    }
    var chips = car.querySelectorAll('.rc-chip');
    for (var i = 0; i < chips.length; i++) {
      var on = i === idx;
      if (chips[i].classList.contains('active') !== on) chips[i].classList.toggle('active', on);
      var sel = on ? 'true' : 'false';
      if (chips[i].getAttribute('aria-selected') !== sel) chips[i].setAttribute('aria-selected', sel);
    }
    var dots = car.querySelectorAll('.rc-dot');
    for (var j = 0; j < dots.length; j++) {
      var onD = j === idx;
      if (dots[j].classList.contains('active') !== onD) dots[j].classList.toggle('active', onD);
      if (onD) { if (dots[j].getAttribute('aria-current') !== 'true') dots[j].setAttribute('aria-current', 'true'); }
      else if (dots[j].hasAttribute('aria-current')) dots[j].removeAttribute('aria-current');
    }
    var prev = car.querySelector('.rc-prev'), next = car.querySelector('.rc-next');
    if (prev && prev.disabled !== (idx <= 0)) prev.disabled = idx <= 0;
    if (next && next.disabled !== (idx >= n - 1)) next.disabled = idx >= n - 1;
  }
  function settleReportCarousel(track) {
    if (!track || !track.isConnected || track._rcTouching) return;
    var car = reportCarouselOf(track);
    if (!car) return;
    var n = track.children.length;
    if (!n) return;
    var idx = (track._rcTargetIdx != null) ? track._rcTargetIdx : reportCarouselIndex(track);
    idx = Math.min(n - 1, Math.max(0, idx));
    var target = reportCarouselSlideOffset(track, idx);
    // 스냅이 미세하게 어긋났거나 중간에서 멈춘 경우 카드 시작점에 정확히 안착시킨다.
    if (Math.abs(track.scrollLeft - target) > 1) track.scrollLeft = target;
    track._rcTargetIdx = null;
    track._rcTargetDist = null;
    setReportCarouselIndicators(car, idx);
    // 스와이프·스무스 스크롤이 완전히 멈춘 뒤에만 높이를 맞춘다.
    fitReportCarouselTrack(track, idx);
  }
  function scheduleReportCarouselSettle(track, delay) {
    if (!track) return;
    clearTimeout(track._rcSettleTimer);
    track._rcSettleTimer = setTimeout(function () { settleReportCarousel(track); }, delay || 140);
  }
  function onReportCarouselScroll(track) {
    if (!track) return;
    if (track._rcTargetIdx != null) {
      var tOff = reportCarouselSlideOffset(track, track._rcTargetIdx);
      var dist = Math.abs(track.scrollLeft - tOff);
      if (dist <= 1) {
        // 목표 카드에 도착 — 높이 동기화는 스크롤이 완전히 멈춘 settle 에서 한다.
        track._rcTargetIdx = null; track._rcTargetDist = null;
      } else if (track._rcTargetDist != null && dist > track._rcTargetDist + 2) {
        // 스무스 이동 중에 사용자가 반대 방향으로 직접 스크롤함 → 프로그램 목표를 버린다.
        track._rcTargetIdx = null; track._rcTargetDist = null;
      } else {
        track._rcTargetDist = dist;
      }
    }
    if (track._rcTargetIdx == null && !track._rcTouching) {
      var car = reportCarouselOf(track);
      if (car) {
        var idx = reportCarouselIndex(track);
        if (car.dataset.index !== String(idx)) setReportCarouselIndicators(car, idx);
      }
    }
    scheduleReportCarouselSettle(track, 140);
  }
  function initReportCarousels() {
    var tracks = document.querySelectorAll('#viewRoot .rc-track');
    for (var i = 0; i < tracks.length; i++) {
      var track = tracks[i];
      var car = reportCarouselOf(track) || track.parentElement;
      var gid = (car && car.getAttribute('data-group-id')) || '';
      var n = track.children.length;
      if (!n) continue;
      var idx = reportCarouselPosMap()[gid] || 0;
      var focus = ui.reportCarouselFocus;
      if (focus && focus.groupId === gid) {
        for (var k = 0; k < n; k++) {
          if (track.children[k].getAttribute('data-report-id') === focus.reportId) { idx = k; break; }
        }
        ui.reportCarouselFocus = null;
      }
      idx = Math.min(n - 1, Math.max(0, idx));
      track._rcTargetIdx = null;
      track._rcTargetDist = null;
      track._rcTouching = false;
      var off = reportCarouselSlideOffset(track, idx);
      if (Math.abs(track.scrollLeft - off) > 0.5) track.scrollLeft = off;
      setReportCarouselIndicators(car, idx);
      fitReportCarouselTrack(track, idx);
    }
  }
  function goReportCarousel(car, idx, smooth) {
    if (!car) return;
    var track = car.querySelector('.rc-track');
    if (!track) return;
    var n = track.children.length;
    if (!n) return;
    idx = Math.min(n - 1, Math.max(0, idx));
    var target = reportCarouselSlideOffset(track, idx);
    track._rcTargetIdx = idx;
    track._rcTargetDist = Math.abs(track.scrollLeft - target);
    setReportCarouselIndicators(car, idx);
    clearTimeout(track._rcSettleTimer);
    if (Math.abs(track.scrollLeft - target) <= 1) {
      track.scrollLeft = target;
      settleReportCarousel(track);
      return;
    }
    if (smooth && track.scrollTo) {
      try { track.scrollTo({ left: target, behavior: 'smooth' }); }
      catch (e) { track.scrollLeft = target; }
    } else {
      track.scrollLeft = target;
    }
    // 스크롤 이벤트가 끊기거나 스무스 이동이 중간에 멈춰도 목표 카드에 정확히 안착하도록 보조 타이머
    scheduleReportCarouselSettle(track, 520);
  }
  function reflowReportCarousels() {
    var tracks = document.querySelectorAll('#viewRoot .rc-track');
    for (var i = 0; i < tracks.length; i++) {
      var track = tracks[i];
      if (!track.children.length) continue;
      var car = reportCarouselOf(track);
      var idx = (car && car.dataset.index != null) ? Number(car.dataset.index) : reportCarouselIndex(track);
      if (!isFinite(idx)) idx = 0;
      idx = Math.min(track.children.length - 1, Math.max(0, idx));
      track._rcTargetIdx = null;
      track._rcTargetDist = null;
      var off = reportCarouselSlideOffset(track, idx);
      if (Math.abs(track.scrollLeft - off) > 1) track.scrollLeft = off;
      setReportCarouselIndicators(car, idx);
      fitReportCarouselTrack(track, idx);
    }
  }

  function openTagGroupModal(groupId) {
    var cfg = tagReportsConfig();
    var g = groupId ? cfg.groups.filter(function (x) { return x.id === groupId; })[0] : null;
    var gSel = g ? bookScopeOf(g) : normBookScope(ui.bookId);
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead(g ? '보고서 그룹 편집' : '보고서 그룹 추가') +
        '<form data-form="tag-group" data-id="' + (g ? esc(g.id) : '') + '">' +
          '<div class="stack">' +
            '<div class="field"><label>그룹 이름</label><input class="input" name="name" maxlength="40" required value="' + esc(g ? g.name : '') + '" placeholder="예: 항목 · 추이 · 카드별"></div>' +
            '<div class="field"><label>표시 가계부</label><select class="select" name="bookId">' + bookScopeOptionsHtml(gSel) + '</select>' +
              '<span class="hint">이 그룹과 리포트를 고른 가계부에서만 보여요. ‘모든 가계부’면 어느 가계부에서나 보여요.</span></div>' +
          '</div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
        '</form>' +
      '</div></div>'
    );
  }

  function openTagReportModal(groupId, reportId) {
    var cfg = tagReportsConfig();
    var g = cfg.groups.filter(function (x) { return x.id === groupId; })[0];
    if (!g) return;
    var rp = reportId ? (g.reports || []).filter(function (x) { return x.id === reportId; })[0] : null;
    var gScope = bookScopeOf(g);
    var rSel = rp ? bookScopeOf(rp) : normBookScope(ui.bookId);
    var scopeFieldHtml = gScope
      ? '<div class="field"><label>표시 가계부</label><input class="input" value="' + esc(bookName(gScope)) + ' (그룹 설정)" disabled>' +
          '<span class="hint">이 그룹이 ‘' + esc(bookName(gScope)) + '’ 전용이라 리포트도 그룹 설정을 따라요. 그룹 편집에서 바꿀 수 있어요.</span></div>'
      : '<div class="field"><label>표시 가계부</label><select class="select" name="bookId">' + bookScopeOptionsHtml(rSel) + '</select>' +
          '<span class="hint">이 리포트를 고른 가계부에서만 보여요. ‘모든 가계부’면 어느 가계부에서나 보여요.</span></div>';
    var tagOpts = allTags().map(function (tg) { return '<option value="' + esc(tg) + '"></option>'; }).join('');
    var defMetric = ui.tagReportTab === 'category' ? 'category' : (ui.tagReportTab === 'card' ? 'tag_card' : 'tag_total');
    var catFilterOpts = catTrendFilterOptions();
    var catSelVal = '';
    if (rp) {
      if (rp.categoryId) catSelVal = 'c:' + rp.categoryId;
      else if (rp.categoryGroup) catSelVal = 'g:' + rp.categoryGroup;
    }
    if (catSelVal && !catFilterOpts.some(function (o) { return o[0] === catSelVal; })) {
      catFilterOpts.push([catSelVal, catTrendFilterLabel(rp) + ' (현재 없음)']);
    }
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead(rp ? '보고서 편집' : '보고서 추가') +
        '<form data-form="tag-report" data-group="' + esc(groupId) + '" data-id="' + (rp ? esc(rp.id) : '') + '">' +
          '<div class="stack">' +
            '<div class="field"><label>리포트 이름</label><input class="input" name="name" maxlength="40" required value="' + esc(rp ? rp.name : '') + '" placeholder="예: 항목 / 추이 / 카드별 / 분류별 / 분류별 추이"></div>' +
            '<div class="form-grid two">' +
              '<div class="field"><label>지표</label><select class="select" name="metric">' + optionsHtml([['tag_total', '항목 — 태그 합계'], ['tag_trend', '추이 — 월별 변화'], ['tag_card', '카드별 — 카드 지출'], ['category', '분류별 — 대분류·소분류 집계'], ['category_trend', '분류별 추이 — 월별 변화']], rp ? rp.metric : defMetric) + '</select></div>' +
              '<div class="field"><label>기간</label><select class="select" name="period">' + optionsHtml(TAG_PERIOD_OPTIONS, rp ? (rp.period || 'month') : 'month') + '</select></div>' +
            '</div>' +
            scopeFieldHtml +
            '<div class="field"><label>분류 필터</label><select class="select" name="categoryFilter">' + optionsHtml(catFilterOpts, catSelVal) + '</select><span class="hint">분류별 추이에서 특정 대분류 전체 또는 소분류 하나만 골라 볼 수 있어요. 전체면 그대로 두세요.</span></div>' +
            '<div class="field"><label>태그 필터 (쉼표 구분 · 비우면 전체 태그)</label><input class="input" name="tags" list="tagReportTagList" value="' + esc(rp && rp.tags ? rp.tags.join(', ') : '') + '" placeholder="예: 카페, 배달"><datalist id="tagReportTagList">' + tagOpts + '</datalist></div>' +
            '<label class="row small bold" style="cursor:pointer"><input type="checkbox" name="excludeCardTag"' + (rp && rp.excludeCardTag ? ' checked' : '') + '> 카드 태그 제외 <span class="muted small">(분류별 집계에서 태그에 ‘카드’가 있는 내역 제외)</span></label>' +
          '</div>' +
          '<div class="form-error alert err mt8 hide"></div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
        '</form>' +
      '</div></div>'
    );
  }

  function openTagHiddenModal() {
    var cfg = tagReportsConfig();
    var sortedGroups = cfg.groups.slice().sort(function (a, b) { return (a.order || 0) - (b.order || 0); });
    var entries = hiddenReportEntries(sortedGroups, ui.bookId);
    var rows = entries.map(function (en) {
      var g = en.group, rp = en.report;
      var scopeName = bookName(en.scopeBookId);
      var label = rp ? (g.name + ' · ' + (rp.name || TAG_METRIC_LABEL[rp.metric] || '리포트')) : g.name;
      var sub = rp ? (TAG_METRIC_LABEL[rp.metric] || rp.metric) : '그룹 전체';
      var targetReport = en.viaGroup ? '' : (rp ? rp.id : '');
      return '<div class="hidden-report-row" data-group="' + esc(g.id) + '" data-report="' + esc(rp ? rp.id : '') + '" data-scope-book="' + esc(en.scopeBookId) + '">' +
        '<div class="hr-main"><span class="hr-name">' + esc(label) + '</span>' +
          '<span class="small muted">' + esc(scopeName) + ' 전용 · ' + esc(sub) + (en.viaGroup ? ' · 그룹 설정' : '') + '</span></div>' +
        '<button type="button" class="btn xs" data-action="tag-hidden-edit" data-group="' + esc(g.id) + '" data-report="' + esc(targetReport) + '">' + (targetReport ? '편집' : '그룹 편집') + '</button>' +
      '</div>';
    }).join('');
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead('숨긴 보고서 (' + entries.length + ')') +
        '<p class="note mb8">지금 가계부 ‘' + esc(bookName(ui.bookId)) + '’에는 보이지 않는 그룹·리포트예요. 삭제된 게 아니며, <b>편집</b>에서 표시 가계부를 바꾸면 여기에도 보여요.</p>' +
        (entries.length ? '<div class="hidden-report-list" id="tagHiddenList">' + rows + '</div>'
          : '<div class="empty">이 가계부에 숨겨진 보고서가 없어요.</div>') +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">닫기</button></div>' +
      '</div></div>'
    );
  }

  // ===========================================================================
  // 16. 뷰: 설정 (기준정보 · 분류/태그/자산/카드 관리 · 고정 금액 · 문자 규칙 · Excel)
  // ===========================================================================
  var SETTINGS_MENU = [
    ['general', '⚙️', '기준정보', '가계부 이름·월 시작일·통화·연결 및 데이터 상태'],
    ['master', '🗂️', '분류·태그·자산·카드', '분류·태그·자산·카드 관리'],
    ['recurring', '📆', '고정 금액', '매월 반복되는 월세·보험·저축·구독'],
    ['sms', '💬', '문자 인식 규칙', '카드·은행 문자 자동 분류 · 가계부 자동 이동 규칙과 테스터'],
    ['excel', '📊', 'Excel 백업·복원', '내역 내보내기와 엑셀 가져오기 이력'],
    ['data', '💾', '데이터 관리', 'JSON 백업·복원과 전체 초기화']
  ];
  function viewSettings() {
    var tab = ui.settingsTab || '';
    var h = '';
    if (!tab || tab === 'menu') {
      h += '<div class="card settings-menu-card">' +
        '<div class="between mb8"><h3>☰ 더보기</h3></div>' +
        '<div class="settings-folder-list">' +
          SETTINGS_MENU.map(function (m) {
            return '<button type="button" class="settings-folder-item" data-action="settings-tab" data-tab="' + m[0] + '">' +
              '<span class="sf-ic" aria-hidden="true">' + m[1] + '</span>' +
              '<span class="sf-main"><b class="sf-title">' + esc(m[2]) + '</b><span class="sf-desc">' + esc(m[3]) + '</span></span>' +
              '<span class="sf-chev" aria-hidden="true">›</span>' +
            '</button>';
          }).join('') +
        '</div>' +
      '</div>';
      return h;
    }
    var item = SETTINGS_MENU.filter(function (m) { return m[0] === tab; })[0];
    h += '<div class="settings-backbar">' +
      '<button type="button" class="btn sm settings-back" data-action="settings-tab" data-tab="">‹ 더보기</button>' +
      (item ? '<span class="settings-subtitle">' + item[1] + ' ' + esc(item[2]) + '</span>' : '') +
    '</div>';
    if (tab === 'general') h += settingsGeneralHtml();
    else if (tab === 'master') h += settingsMasterHtml();
    else if (tab === 'recurring') h += settingsRecurringHtml();
    else if (tab === 'sms') h += settingsSmsHtml();
    else if (tab === 'excel') h += settingsExcelHtml();
    else if (tab === 'data') h += settingsDataHtml();
    return h;
  }

  function settingsDataHtml() {
    var h = '<div class="card mt8"><h3>💾 데이터 백업 · 복원</h3>' +
      '<p class="note mt4 mb8">전체 데이터를 JSON 파일로 내려받거나, 백업 파일로 되돌립니다. Excel 백업·복원은 “📊 Excel 백업” 탭에서도 할 수 있습니다.</p>' +
      '<div class="backup-actions">' +
        '<button type="button" class="btn primary" data-action="json-export">JSON 전체 백업 내려받기</button>' +
        '<label class="btn" style="margin:0">JSON 백업 복원<input type="file" id="jsonRestoreFile" accept=".json,application/json" class="hide" data-filter="json-restore"></label>' +
      '</div>' +
    '</div>';
    h += '<div class="card"><h3>🧹 전체 초기화</h3>' +
      '<div class="danger-zone">' +
        '<h4>⚠️ 모든 기록 삭제</h4>' +
        '<p class="reset-warn">거래 내역 · 예산 · 고정 금액 · 할 일 · 메모 · 문자 규칙 · 가져오기 이력 · 태그 속성/리포트 설정을 모두 삭제합니다. 가계부(4개) · 분류 · 자산 · 카드 · 기준정보는 유지됩니다.' + (isSupabaseSession() ? '<br><b>현재 Supabase 실DB 연동 중</b>이라 모든 멤버의 ledger_* 기록이 실제 DB에서도 삭제됩니다.' : '') + '</p>' +
        '<div class="mt8"><button type="button" class="btn danger sm" data-action="reset-all">전체 초기화…</button></div>' +
      '</div>' +
    '</div>';
    return h;
  }

  function settingsGeneralHtml() {
    var s = store.settings;
    var tzList = TIMEZONES.slice();
    if (s.timezone && tzList.indexOf(s.timezone) < 0) tzList.push(s.timezone);
    var subCur = s.subCurrency != null ? s.subCurrency : ((settingsExtra() && settingsExtra().subCurrency) || '');
    var h = '<div class="card mt8">' +
      '<h3 class="mb8">가계부 기준정보</h3>' +
      '<form data-form="settings-general" class="form-grid two">' +
        '<div class="field span2"><label for="setName">가계부 이름</label><input class="input" id="setName" name="householdName" type="text" maxlength="60" value="' + esc(s.householdName) + '"></div>' +
        '<div class="field"><label for="setMonthStart">월 시작일</label><select class="select" id="setMonthStart" name="monthStartDay">' + optionsHtml(Array.from({ length: 28 }, function (_, i) { return [i + 1, i + 1 + '일']; }), s.monthStartDay) + '</select><span class="hint">1 = 달력 월(1일~말일), 25 = 매월 25일~다음달 24일이 한 달</span></div>' +
        '<div class="field"><label for="setWeekStart">주 시작 요일</label><select class="select" id="setWeekStart" name="weekStartDow">' + optionsHtml(WEEKDAYS.map(function (w, i) { return [i, w + '요일']; }), s.weekStartDow) + '</select><span class="hint">달력의 첫 칸과 “주간 합계” 기준</span></div>' +
        '<div class="field"><label for="setCurrency">기본통화</label><select class="select" id="setCurrency" name="currency">' + optionsHtml([['KRW', 'KRW — 원'], ['USD', 'USD — 달러'], ['JPY', 'JPY — 엔'], ['EUR', 'EUR — 유로']], s.currency) + '</select></div>' +
        '<div class="field"><label for="setSubCurrency">보조통화</label><select class="select" id="setSubCurrency" name="subCurrency">' + optionsHtml(SUB_CURRENCIES, subCur) + '</select><span class="hint">여행·해외 결제 보조 표시용</span></div>' +
        '<div class="field"><label for="setTimezone">타임존</label><select class="select" id="setTimezone" name="timezone">' + optionsHtml(tzList.map(function (tz) { return [tz, tz]; }), s.timezone || 'Asia/Seoul') + '</select></div>' +
        '<div class="field" style="justify-content:flex-end"><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div>';

    var supa = isSupabaseSession();
    var cfgNow = supaCfg();
    h += '<div class="card more-status"><h3 class="mb8">연결 · 데이터 상태</h3>' +
      '<div class="kv"><span class="k">모드</span><span class="v">' + (supa ? '🔐 Supabase 실시간 동기화 (실제 DB)' : '🧪 데모 모드 · localStorage 샌드박스') + '</span></div>' +
      (supa ? '<div class="kv"><span class="k">로그인 계정</span><span class="v">' + esc(session.email || '') + '</span></div>' : '') +
      (supa ? '<div class="kv"><span class="k">프로젝트</span><span class="v" style="word-break:break-all">' + esc(cfgNow.url.replace(/^https:\/\//, '')) + '</span></div>' : '') +
      (supa ? '<div class="kv"><span class="k">마지막 동기화</span><span class="v">' + esc(syncStatusLabel()) + '</span></div>' : '') +
      (supa && (store.members || []).length ? '<div class="kv"><span class="k">구성원</span><span class="v">' + esc((store.members || []).map(function (m) { return m.displayName; }).join(' · ')) + '</span></div>' : '') +
      '<div class="kv"><span class="k">가계부</span><span class="v">' + store.books.length + '개</span></div>' +
      '<div class="kv"><span class="k">거래 내역</span><span class="v">' + store.transactions.length + '건</span></div>' +
      '<div class="kv"><span class="k">분류</span><span class="v">' + store.categories.length + '개</span></div>' +
      '<div class="kv"><span class="k">자산 · 카드</span><span class="v">' + store.assets.length + ' · ' + store.cards.length + '</span></div>' +
      '<div class="kv"><span class="k">저장 위치</span><span class="v">' + (supa ? 'Supabase PostgreSQL (ledger_* · RLS)' : '이 브라우저 localStorage (데모 샌드박스)') + '</span></div>' +
      '<div class="row wrap mt12">' +
        (supa ? '<button type="button" class="btn sm" data-action="sync-now">지금 동기화</button>' : '<button type="button" class="btn danger sm" data-action="reset-demo">데모 데이터 초기화</button>') +
        '<button type="button" class="btn sm" data-action="logout">로그아웃</button>' +
      '</div>' +
      '<p class="note mt8">' + (supa
        ? '이 화면의 데이터는 Supabase(PostgreSQL + RLS)의 ledger_* 테이블과 1:1로 동기화됩니다. 다른 기기에서 바꾼 내용은 Realtime 으로 즉시 반영되고, 탭 복귀·포커스 시 즉시 재조회 + 30초 백업 폴링으로 보완합니다. 저장소에는 공개 publishable 키만 쓰며 service_role 키는 쓰지 않습니다.'
        : '데모 모드 데이터는 이 브라우저의 localStorage 샌드박스에만 저장되며 실제 Supabase DB와는 완전히 분리되어 있습니다.') +
      '</p>' +
    '</div>';
    return h;
  }

  function settingsMasterHtml() {
    var mt = ui.masterTab;
    var h = '<div class="seg mt8 mb8">' +
      [['categories', '분류'], ['tags', '태그'], ['assets', '자산'], ['cards', '카드']].map(function (t) {
        return '<button type="button" class="' + (mt === t[0] ? 'active' : '') + '" data-action="master-tab" data-tab="' + t[0] + '">' + t[1] + '</button>';
      }).join('') + '</div>';

    if (mt === 'categories') {
      var catOrderEdit = !!ui.catOrderEdit;
      h += '<div class="card"><div class="between mb8"><h3>분류 관리 <span class="muted small">' + store.categories.length + '개</span></h3>' +
        '<div class="row cat-master-head-actions">' +
          '<button type="button" class="btn sm' + (catOrderEdit ? ' primary' : '') + '" data-action="cat-order-edit" aria-pressed="' + (catOrderEdit ? 'true' : 'false') + '">' + (catOrderEdit ? '편집 완료' : '편집') + '</button>' +
          '<button type="button" class="btn sm primary" data-action="cat-add">＋ 분류 추가</button>' +
        '</div></div>';
      if (catOrderEdit) h += '<p class="note mb8 cat-order-hint">↑ / ↓ 버튼으로 대분류(그룹)와 소분류 순서를 바꿉니다. 바꾼 순서는 분류 선택 팝업 · 통계/보고서 분류 필터에도 바로 반영·저장됩니다.</p>';
      h += '<div class="master-list' + (catOrderEdit ? ' cat-order-editing' : '') + '">';
      var byParent = categoryGroupsMap(store.categories);
      var parentKeys = categoryParentOrder(store.categories);
      parentKeys.forEach(function (p, gi) {
        var items = byParent[p].slice().sort(categorySortCmp);
        h += '<div class="cat-group" data-parent="' + esc(p) + '">';
        h += '<div class="date-group-title cat-group-head" style="padding-top:8px"><span class="cat-group-title">' + esc((PARENT_EMOJI[p] || '📌') + ' ' + p) + '</span><span class="cat-group-tools">';
        if (catOrderEdit) {
          h += '<button type="button" class="icon-btn cat-order-btn" data-action="cat-group-up" data-parent="' + esc(p) + '"' + (gi === 0 ? ' disabled' : '') + ' title="대분류 위로" aria-label="' + esc(p) + ' 대분류 위로 이동">↑</button>' +
            '<button type="button" class="icon-btn cat-order-btn" data-action="cat-group-down" data-parent="' + esc(p) + '"' + (gi >= parentKeys.length - 1 ? ' disabled' : '') + ' title="대분류 아래로" aria-label="' + esc(p) + ' 대분류 아래로 이동">↓</button>';
        }
        h += '<button type="button" class="btn xs cat-sub-add-btn" data-action="cat-add-sub" data-parent="' + esc(p) + '" title="' + esc(p) + ' 대분류에 소분류 추가">＋ 소분류 추가</button></span></div>';
        items.forEach(function (c, ci) {
          h += '<div class="settings-row" data-cat-id="' + esc(c.id) + '" data-cat-parent="' + esc(c.parent) + '" data-cat-name="' + esc(c.name) + '">' +
            '<div class="sr-main"><div class="sr-title">' + esc(c.name) + ' <span class="badge' + (isSavingsCategory(c) ? ' saving' : '') + '">' + esc(KIND_LABEL[catEffectiveKind(c)] || c.kind) + '</span></div>' +
            '<div class="sr-sub">' + esc(c.bookId ? bookName(c.bookId) : '모든 가계부 공통') + '</div></div>' +
            '<div class="sr-actions">' +
              (catOrderEdit
                ? '<span class="cat-order-tools">' +
                    '<button type="button" class="icon-btn cat-order-btn" data-action="cat-item-up" data-id="' + esc(c.id) + '"' + (ci === 0 ? ' disabled' : '') + ' title="소분류 위로" aria-label="' + esc(c.name) + ' 소분류 위로 이동">↑</button>' +
                    '<button type="button" class="icon-btn cat-order-btn" data-action="cat-item-down" data-id="' + esc(c.id) + '"' + (ci >= items.length - 1 ? ' disabled' : '') + ' title="소분류 아래로" aria-label="' + esc(c.name) + ' 소분류 아래로 이동">↓</button>' +
                  '</span>'
                : '<button type="button" class="icon-btn" data-action="cat-edit" data-id="' + esc(c.id) + '" title="수정">✏️</button>' +
                  '<button type="button" class="icon-btn" data-action="cat-delete" data-id="' + esc(c.id) + '" title="삭제">🗑️</button>') +
            '</div></div>';
        });
        h += '</div>';
      });
      h += '</div></div>';
    } else if (mt === 'tags') {
      var counts = tagCountsMap();
      var tags = allKnownTags();
      var meta = tagMeta();
      var favCount = tags.filter(function (tg) { return meta[tg] && meta[tg].favorite; }).length;
      h += '<div class="card"><div class="between mb8"><h3>태그 속성 관리 <span class="muted small">' + tags.length + '개 · 즐겨찾기 ' + favCount + '</span></h3><button type="button" class="btn sm primary" data-action="tag-add">＋ 태그 추가</button></div>';
      h += '<p class="note mb8">태그별 <b>색상</b> · <b>즐겨찾기 고정</b>(＋ 신규 내역 입력 화면의 “즐겨 찾는 태그” 칩에 먼저 표시) · <b>표시 순서</b>(↑↓)를 관리합니다.</p>';
      if (!tags.length) h += '<div class="empty">사용 중인 태그가 없어요.</div>';
      else {
        h += '<div class="master-list">';
        tags.forEach(function (tg, i) {
          var m = meta[tg] || {};
          var color = tagColor(tg);
          h += '<div class="tag-attr-row" data-tag="' + esc(tg) + '">' +
            '<span class="tag-color-dot" style="background:' + color + '"></span>' +
            '<div class="tag-attr-main"><div class="tag-attr-title"><span style="color:' + color + '">#' + esc(tg) + '</span>' +
              (m.favorite ? ' <span class="badge accent">⭐ 즐겨찾기</span>' : '') +
              '<span class="badge">' + (counts[tg] || 0) + '건</span><span class="muted small">순서 ' + (i + 1) + '</span></div>' +
              '<div class="tag-attr-sub">색상 ' + esc(color) + (m.favorite ? ' · 입력 화면 즐겨찾기 칩 고정' : '') + '</div></div>' +
            '<div class="tag-attr-actions">' +
              '<button type="button" class="btn xs' + (m.favorite ? ' primary' : '') + '" data-action="tag-fav" data-tag="' + esc(tg) + '" title="즐겨찾기 고정">' + (m.favorite ? '⭐ 고정' : '☆ 고정') + '</button>' +
              '<button type="button" class="btn xs" data-action="tag-color" data-tag="' + esc(tg) + '" title="색상 변경">🎨</button>' +
              '<button type="button" class="icon-btn" data-action="tag-move" data-tag="' + esc(tg) + '" data-dir="-1" title="위로"' + (i === 0 ? ' disabled' : '') + '>↑</button>' +
              '<button type="button" class="icon-btn" data-action="tag-move" data-tag="' + esc(tg) + '" data-dir="1" title="아래로"' + (i === tags.length - 1 ? ' disabled' : '') + '>↓</button>' +
              '<button type="button" class="icon-btn" data-action="tag-rename" data-tag="' + esc(tg) + '" title="이름 바꾸기">✏️</button>' +
              '<button type="button" class="icon-btn" data-action="tag-delete" data-tag="' + esc(tg) + '" title="태그 삭제">🗑️</button>' +
            '</div></div>';
        });
        h += '</div>';
      }
      h += '</div>';
      h += '<div class="card"><h3>🔀 태그 일괄 조정</h3>' +
        '<p class="note mt4 mb8">기존 태그를 다른 태그명으로 한 번에 치환·병합합니다. 영향받는 모든 거래(ledger_transactions) · 할 일 · 메모 · 태그 속성이 함께 바뀝니다.</p>' +
        '<form data-form="tag-bulk" class="bulk-tag-form">' +
          '<div class="field"><label>치환할 태그</label><select class="select" name="fromTag">' + (tags.length ? tags.map(function (tg) { return '<option value="' + esc(tg) + '">#' + esc(tg) + ' (' + (counts[tg] || 0) + '건)</option>'; }).join('') : '<option value="">태그 없음</option>') + '</select></div>' +
          '<span class="muted bold" style="padding-bottom:8px">→</span>' +
          '<div class="field"><label>새 태그명 (기존 이름이면 병합)</label><input class="input" name="toTag" list="bulkTagTo" placeholder="예: 장보기" maxlength="40"><datalist id="bulkTagTo">' + tags.map(function (tg) { return '<option value="' + esc(tg) + '"></option>'; }).join('') + '</datalist></div>' +
          '<button type="submit" class="btn primary" style="height:37px">일괄 치환</button>' +
        '</form></div>';
    } else if (mt === 'assets') {
      h += '<div class="card"><div class="between mb8"><h3>자산 관리</h3><button type="button" class="btn sm primary" data-action="asset-add">＋ 자산 추가</button></div><div class="master-list">';
      store.assets.forEach(function (a) {
        h += '<div class="settings-row"><div class="sr-main"><div class="sr-title">' + esc(a.name) + ' <span class="badge">' + esc(ASSET_TYPE_LABEL[a.type] || a.type) + '</span></div>' +
          '<div class="sr-sub">' + esc([a.institution, a.accountMasked, '초기 ' + fmtWon(a.initialBalance)].filter(Boolean).join(' · ')) + '</div></div>' +
          '<div class="sr-actions"><button type="button" class="icon-btn" data-action="asset-edit" data-id="' + esc(a.id) + '" title="수정">✏️</button><button type="button" class="icon-btn" data-action="asset-delete" data-id="' + esc(a.id) + '" title="삭제">🗑️</button></div></div>';
      });
      if (!store.assets.length) h += '<div class="empty">등록된 자산이 없어요.</div>';
      h += '</div></div>';
    } else if (mt === 'cards') {
      h += '<div class="card"><div class="between mb8"><h3>카드 관리 <span class="muted small">' + store.cards.length + '개</span></h3><button type="button" class="btn sm primary" data-action="card-add">＋ 카드 추가</button></div>' +
        '<p class="note mb8 card-order-hint">↑ ↓ 로 카드를 위아래로 옮기면 카드 탭·카드 선택 팝업의 순서가 함께 바뀌고 저장됩니다. 🎁 는 복지카드 연간 한도 설정입니다.</p>' +
        '<div class="master-list card-order-list">';
      store.cards.forEach(function (c, ci) {
        var wfcC = welfareConfigFor(c);
        var wfBadge = (wfcC && wfcC.enabled) ? ' <span class="badge accent">🎁 복지카드</span>' : '';
        h += '<div class="settings-row card-manage-row" data-card-row="' + esc(c.id) + '" data-card-order="' + (ci + 1) + '"><div class="sr-main"><div class="sr-title">' + esc(c.name) + ' <span class="badge">' + esc(CARD_TYPE_LABEL[c.type] || c.type) + '</span>' + (c.instant ? ' <span class="badge warn">즉시결제 정산판</span>' : '') + wfBadge + '</div>' +
          '<div class="sr-sub">' + esc([c.issuer, c.last4 ? '끝 ' + c.last4 : null, c.monthlyTarget ? '월 실적 ' + fmtWon(c.monthlyTarget) : '실적 목표 없음', '기본 ' + (c.defaultBookId ? bookName(c.defaultBookId) : '-'), c.settlementDay ? '매월 ' + c.settlementDay + '일 정산' : null].filter(Boolean).join(' · ')) + '</div></div>' +
          '<div class="sr-actions card-order-actions">' +
            '<button type="button" class="icon-btn cat-order-btn card-order-btn" data-action="card-move-up" data-id="' + esc(c.id) + '"' + (ci === 0 ? ' disabled' : '') + ' title="위로" aria-label="' + esc(c.name) + ' 카드 위로 이동">↑</button>' +
            '<button type="button" class="icon-btn cat-order-btn card-order-btn" data-action="card-move-down" data-id="' + esc(c.id) + '"' + (ci >= store.cards.length - 1 ? ' disabled' : '') + ' title="아래로" aria-label="' + esc(c.name) + ' 카드 아래로 이동">↓</button>' +
            '<button type="button" class="icon-btn" data-action="welfare-edit" data-id="' + esc(c.id) + '" title="복지카드 설정" aria-label="' + esc(c.name) + ' 복지카드 설정">🎁</button>' +
            '<button type="button" class="icon-btn" data-action="card-edit" data-id="' + esc(c.id) + '" title="수정">✏️</button>' +
            '<button type="button" class="icon-btn" data-action="card-delete" data-id="' + esc(c.id) + '" title="삭제">🗑️</button>' +
          '</div></div>';
      });
      if (!store.cards.length) h += '<div class="empty">등록된 카드가 없어요.</div>';
      h += '</div></div>';
    }
    return h;
  }

  function settingsRecurringHtml() {
    var recKind = ui.recKind || 'all';
    var recStatus = ui.recStatus || 'all';
    var allRec = store.recurring || [];
    var recKindOf = function (r) { return r.kind === 'income' ? 'income' : (r.kind === 'transfer' ? 'transfer' : 'expense'); };
    var kindDefs = [['all', '전체'], ['expense', '지출'], ['income', '수입']];
    if (allRec.some(function (r) { return recKindOf(r) === 'transfer'; })) kindDefs.push(['transfer', KIND_LABEL.transfer]);
    if (recKind !== 'all' && !kindDefs.some(function (d) { return d[0] === recKind; })) recKind = 'all';
    var kindCounts = { all: allRec.length, expense: 0, income: 0, transfer: 0 };
    var sumByKind = { expense: { active: 0, activeN: 0, inactive: 0, inactiveN: 0 }, income: { active: 0, activeN: 0, inactive: 0, inactiveN: 0 }, transfer: { active: 0, activeN: 0, inactive: 0, inactiveN: 0 } };
    allRec.forEach(function (r) {
      var k = recKindOf(r);
      kindCounts[k] = (kindCounts[k] || 0) + 1;
      var b = sumByKind[k], amt = Number(r.amount) || 0;
      if (!b) return;
      if (r.active) { b.active += amt; b.activeN++; } else { b.inactive += amt; b.inactiveN++; }
    });
    var kindList = allRec.filter(function (r) { return recKind === 'all' || recKindOf(r) === recKind; });
    var activeAll = kindList.filter(function (r) { return !!r.active; });
    var inactiveAll = kindList.filter(function (r) { return !r.active; });
    var sumOf = function (arr) { return arr.reduce(function (s, r) { return s + (Number(r.amount) || 0); }, 0); };

    // 유형(지출/수입) 필터 · 상태(사용 중/미사용) 필터 · 유형별 사용 중 합계 요약
    var h = '<div class="card mt8 rec-card"><div class="between mb8"><div><h3>📆 고정 금액 관리 <span class="muted small">매월 반복</span></h3><p class="note">고정 가계부에 매월 반영할 항목입니다. <b>자동 반영</b>을 켠 활성 규칙은 로그인·데이터 로드·월/가계부 전환 시 반영일(말일 보정)이 지나면 자동으로 거래가 생성됩니다. “이번 달 반영”은 선택한 달(' + esc(monthLabel(ui.month)) + ')에 거래를 생성합니다.</p></div>' +
      '<div class="row wrap rec-head-actions"><button type="button" class="btn sm primary" data-action="rec-post-all">이번 달 고정지출 반영</button><button type="button" class="btn sm" data-action="rec-add">＋ 고정 금액 추가</button></div></div>';
    h += '<div class="rec-filters">' +
      '<div class="seg rec-kind-seg" role="tablist" aria-label="고정 금액 유형">' + kindDefs.map(function (d) {
        var kOn = recKind === d[0];
        return '<button type="button" class="' + (kOn ? 'active' : '') + '" role="tab" aria-selected="' + (kOn ? 'true' : 'false') + '" data-action="rec-kind-filter" data-val="' + d[0] + '">' + d[1] + ' <span class="rec-fcount">' + (kindCounts[d[0]] || 0) + '</span></button>';
      }).join('') + '</div>' +
      '<div class="seg rec-status-seg" role="tablist" aria-label="고정 금액 사용 상태">' +
        [['all', '전체', kindList.length], ['active', '사용 중', activeAll.length], ['inactive', '미사용', inactiveAll.length]].map(function (d) {
          var sOn = recStatus === d[0];
          return '<button type="button" class="' + (sOn ? 'active' : '') + '" role="tab" aria-selected="' + (sOn ? 'true' : 'false') + '" data-action="rec-status-filter" data-val="' + d[0] + '">' + d[1] + ' <span class="rec-fcount">' + d[2] + '</span></button>';
        }).join('') + '</div>' +
      '</div>';
    h += '<div class="rec-summary" id="recSummary">';
    [['expense', KIND_LABEL.expense], ['income', KIND_LABEL.income], ['transfer', KIND_LABEL.transfer]].forEach(function (kd) {
      if (recKind !== 'all' && recKind !== kd[0]) return;
      var sb = sumByKind[kd[0]];
      if (kd[0] === 'transfer' && !sb.activeN && !sb.inactiveN) return;
      h += '<div class="rec-sum-item ' + kd[0] + '" data-rec-summary="' + kd[0] + '" data-active-count="' + sb.activeN + '" data-active-sum="' + sb.active + '" data-inactive-count="' + sb.inactiveN + '" data-inactive-sum="' + sb.inactive + '">' +
        '<div class="rec-sum-label">사용 중 ' + kd[1] + ' 합계</div>' +
        '<div class="rec-sum-amount">' + fmtWon(sb.active) + '</div>' +
        '<div class="rec-sum-sub">' + sb.activeN + '건 사용 중 · ' + sb.inactiveN + '건 미사용</div>' +
      '</div>';
    });
    h += '</div>';

    if (!allRec.length) {
      h += '<div class="empty">등록된 고정 금액이 없어요.</div></div>';
      return h;
    }

    var groups = [];
    if (recStatus !== 'inactive') groups.push({ key: 'active', label: '사용 중', rows: activeAll });
    if (recStatus !== 'active') groups.push({ key: 'inactive', label: '미사용', rows: inactiveAll });
    var shownN = groups.reduce(function (n, g) { return n + g.rows.length; }, 0);
    if (!shownN) {
      h += '<div class="empty">조건에 맞는 고정 금액이 없어요.' + ((recKind !== 'all' || recStatus !== 'all') ? '<div class="mt8"><button type="button" class="btn sm" data-action="rec-filter-reset">전체 보기</button></div>' : '') + '</div>';
    }
    groups.forEach(function (g) {
      if (!g.rows.length) return;
      var gs = sumOf(g.rows);
      h += '<div class="rec-group" data-rec-group="' + g.key + '" data-rec-count="' + g.rows.length + '" data-rec-sum="' + gs + '">' +
        '<div class="rec-group-head"><span class="rec-group-title"><span class="rec-dot" aria-hidden="true"></span>' + g.label + '</span>' +
        '<span class="rec-group-meta">' + g.rows.length + '건 · ' + fmtWon(gs) + '</span></div>';
      g.rows.slice().sort(function (a, b) { return a.dayOfMonth - b.dayOfMonth; }).forEach(function (r) {
        var c = catById(r.categoryId);
        var card = r.cardId ? cardById(r.cardId) : null;
        var asset = r.assetId ? assetById(r.assetId) : null;
        var postedThisMonth = store.transactions.some(function (t) { return t.recurringRuleId === r.id && t.date.slice(0, 7) === ui.month; });
        var dupThisMonth = !postedThisMonth && !!recurringDupReason(r, ui.month);
        h += '<div class="settings-row rec-row ' + (r.active ? 'rec-active' : 'rec-inactive') + '" data-rec-id="' + esc(r.id) + '" data-kind="' + recKindOf(r) + '" data-auto-post="' + (r.autoPost ? '1' : '0') + '" data-active="' + (r.active ? '1' : '0') + '">' +
          '<div class="sr-main"><div class="sr-title"><span class="rec-name">' + esc(r.name) + '</span>' + '<span class="badge ' + (r.kind === 'income' ? 'income' : (r.kind === 'transfer' ? 'saving' : 'expense')) + '">' + esc(KIND_LABEL[r.kind] || r.kind) + '</span>' + (r.autoPost ? '<span class="badge accent">자동 반영</span>' : '') + (!r.active ? '<span class="badge">중지</span>' : '') + (postedThisMonth ? '<span class="badge ok">이번 달 반영됨</span>' : (dupThisMonth ? '<span class="badge">동일 내역 있음</span>' : '')) + '</div>' +
          '<div class="sr-sub">' + esc(bookName(r.bookId)) + ' · 매월 ' + r.dayOfMonth + '일 · ' + fmtWon(r.amount) + ' · ' + esc(c ? c.parent + ' · ' + c.name : '분류 없음') + (card ? ' · ' + card.name : asset ? ' · ' + asset.name : '') + '</div></div>' +
          '<div class="rec-bottom">' +
            '<div class="rec-toggle-bar">' +
              '<button type="button" class="btn xs rec-toggle-btn' + (r.autoPost ? ' primary' : '') + '" data-action="rec-toggle-auto" data-id="' + esc(r.id) + '" aria-pressed="' + (r.autoPost ? 'true' : 'false') + '">자동 반영 ' + (r.autoPost ? '켜짐' : '꺼짐') + '</button>' +
              '<button type="button" class="btn xs rec-toggle-btn' + (r.active ? ' primary' : '') + '" data-action="rec-toggle" data-id="' + esc(r.id) + '" aria-pressed="' + (r.active ? 'true' : 'false') + '" title="' + (r.active ? '누르면 이 규칙을 중지합니다' : '누르면 이 규칙을 다시 사용합니다') + '">' + (r.active ? '사용 중' : '중지됨') + '</button>' +
            '</div>' +
            '<div class="sr-actions">' +
              (postedThisMonth
                ? '<button type="button" class="btn xs" data-action="rec-unpost" data-id="' + esc(r.id) + '">반영 취소</button>'
                : '<button type="button" class="btn xs primary" data-action="rec-post" data-id="' + esc(r.id) + '">이번 달 반영</button>') +
              '<button type="button" class="icon-btn" data-action="rec-edit" data-id="' + esc(r.id) + '" title="수정">✏️</button>' +
              '<button type="button" class="icon-btn" data-action="rec-delete" data-id="' + esc(r.id) + '" title="삭제">🗑️</button>' +
            '</div>' +
          '</div></div>';
      });
      h += '</div>';
    });
    h += '</div>';
    return h;
  }

  function settingsSmsHtml() {
    var h = '';
    // 1) 통합 문자 자동화 규칙 — 제목 치환 · 가계부 이동 · 분류 자동 지정을 키워드 하나로 한 번에
    var uniGroups = smsUnifiedGroups();
    h += '<div class="card mt8 sms-unified-card"><div class="between mb8"><div><h3>💬 문자 자동화 규칙</h3><p class="note">키워드 하나로 <b>제목 치환 · 가계부 이동 · 분류 자동 지정</b>을 한 번에 설정합니다. 예: “에버온” → 제목 “전기차 충전” / 공용 / 교통 &gt; 전기차 충전비. 키워드와 함께 세 가지 중 원하는 것만 골라 채워도 됩니다. 여러 키워드는 <b>쉼표(,)</b>로 한 번에: <code>의원, 병원</code>.</p></div>' +
      '<button type="button" class="btn sm primary" data-action="sms-unified-add">＋ 규칙 추가</button></div><div class="master-list">';
    if (!uniGroups.length) h += '<div class="empty">등록된 문자 자동화 규칙이 없어요. 예: “에버온” → 전기차 충전 / 공용 / 교통 &gt; 전기차 충전비</div>';
    uniGroups.forEach(function (g, i) {
      var bookLabel = g.bookId ? bookName(g.bookId) : '';
      var catLabel = smsUnifiedCategoryText(g);
      var badges = '';
      if (g.replace) badges += '<span class="badge ok">제목 → ' + esc(g.replace) + '</span>';
      if (bookLabel) badges += '<span class="badge blue">가계부 → ' + esc(bookLabel) + '</span>';
      if (catLabel) badges += '<span class="badge warn">분류 → ' + esc(catLabel) + '</span>';
      if (!g.active) badges += '<span class="badge">꺼짐</span>';
      var parts = [];
      if (g.replace) parts.push('제목을 “' + esc(g.replace) + '”로 바꿉니다');
      if (bookLabel) parts.push(esc(bookLabel) + ' 가계부로 이동');
      if (catLabel) parts.push('분류는 ' + esc(catLabel));
      var summary = parts.join(' · ');
      var isRegex = g.replaceRule && g.replaceRule.matchMode === 'regex';
      var isRawReplace = g.replaceRule && (g.replaceRule.targetField || 'raw') !== 'merchant';
      h += '<div class="settings-row sms-uni-row' + (g.active ? ' uni-active' : ' uni-inactive') + '" data-uni-uid="' + esc(g.uid) + '" data-uni-keyword="' + esc(g.keyword) + '" data-uni-replace="' + esc(g.replace) + '" data-uni-book="' + esc(g.bookId || '') + '" data-uni-category="' + esc(g.categoryId || '') + '" data-uni-active="' + (g.active ? '1' : '0') + '">' +
        '<div class="sr-main"><div class="sr-title"><span class="badge accent">키워드</span><span class="uni-kw">“' + esc(g.keyword) + '”</span>' + ((g.keywords && g.keywords.length > 1) ? '<span class="badge">' + g.keywords.length + '개</span>' : '') + badges + (isRegex ? '<span class="badge">정규식</span>' : '') + '</div>' +
        '<div class="sr-sub">우선순위 ' + (i + 1) + ' · ' + (summary || '동작 없음') + (isRawReplace ? ' · 원문 치환' : '') + '</div></div>' +
        '<div class="uni-bottom">' +
          '<button type="button" class="btn xs rec-toggle-btn' + (g.active ? ' primary' : '') + '" data-action="sms-unified-toggle" data-uid="' + esc(g.uid) + '" aria-pressed="' + (g.active ? 'true' : 'false') + '">' + (g.active ? '사용 중' : '꺼짐') + '</button>' +
          '<div class="sr-actions">' +
            '<button type="button" class="icon-btn" data-action="sms-unified-up" data-uid="' + esc(g.uid) + '" title="위로" aria-label="위로 이동"' + (i === 0 ? ' disabled' : '') + '>↑</button>' +
            '<button type="button" class="icon-btn" data-action="sms-unified-down" data-uid="' + esc(g.uid) + '" title="아래로" aria-label="아래로 이동"' + (i === uniGroups.length - 1 ? ' disabled' : '') + '>↓</button>' +
            '<button type="button" class="icon-btn" data-action="sms-unified-edit" data-uid="' + esc(g.uid) + '" title="수정" aria-label="수정">✏️</button>' +
            '<button type="button" class="icon-btn" data-action="sms-unified-delete" data-uid="' + esc(g.uid) + '" title="삭제" aria-label="삭제">🗑️</button>' +
          '</div>' +
        '</div></div>';
    });
    h += '</div><p class="note mt8">기존 저장 형식 그대로 <b>ledger_sms_rules</b>(제목 치환)와 <b>ledger_settings.extra</b>(가계부 이동 · 분류 자동 지정)에 나뉘어 저장됩니다 — 쉼표로 넣은 여러 키워드는 <b>키워드별 규칙 행으로 펼쳐 저장</b>되어 별도 SQL·Edge Function 재배포 없이 bright-function 과 아래 문자 테스터에 바로 적용됩니다.</p></div>';

    // 2) 제외 규칙 — 걸리면 문자를 기록하지 않음 (항상 먼저 적용)
    var excludes = store.smsRules.filter(function (r) { return r.ruleType !== 'replace'; })
      .slice().sort(function (a, b) { return (a.priority || 100) - (b.priority || 100); });
    h += '<div class="card sms-exclude-card"><div class="between mb8"><div><h3>🚫 제외 규칙</h3><p class="note">문자에 패턴(예: 정수기)이 포함되면 가계부에 기록하지 않고 건너뜁니다. 다른 규칙보다 항상 먼저 적용됩니다.</p></div>' +
      '<button type="button" class="btn sm primary" data-action="sms-add">＋ 제외 규칙</button></div><div class="master-list">';
    if (!excludes.length) h += '<div class="empty">등록된 제외 규칙이 없어요.</div>';
    excludes.forEach(function (r) {
      h += '<div class="settings-row">' +
        '<div class="sr-main"><div class="sr-title"><span class="badge expense">제외</span> ' + esc(r.name || '(이름 없음)') + (r.active === false ? ' <span class="badge">꺼짐</span>' : '') + '</div>' +
        '<div class="sr-sub"><code>' + esc(r.matchMode) + '</code> “' + esc(r.pattern) + '” · 우선순위 ' + (r.priority || 100) + '</div></div>' +
        '<div class="sr-actions">' +
          '<button type="button" class="btn xs" data-action="sms-toggle" data-id="' + esc(r.id) + '">' + (r.active === false ? '켜기' : '끄기') + '</button>' +
          '<button type="button" class="icon-btn" data-action="sms-edit" data-id="' + esc(r.id) + '" title="수정">✏️</button>' +
          '<button type="button" class="icon-btn" data-action="sms-delete" data-id="' + esc(r.id) + '" title="삭제">🗑️</button>' +
        '</div></div>';
    });
    h += '</div></div>';

    // 문자 인식 테스터
    h += '<div class="card"><h3 class="mb8">🧪 문자 인식 테스터</h3>' +
      '<p class="note mb8">sms-ingest Edge Function 과 같은 규칙·정규식(parser.ts 를 JS 로 이식)으로 미리 결과를 확인합니다. 실제 DB에는 저장하지 않습니다.</p>' +
      '<div class="field"><label for="smsTestInput">문자 원문</label>' +
      '<textarea class="textarea" id="smsTestInput" rows="3" placeholder="[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스">[신한카드] 승인 홍*동 15,000원 일시불 12/19 14:32 (주)스타벅스</textarea></div>' +
      '<div class="field mt8"><label for="smsTestOwner">소유자 힌트 (선택)</label>' +
      '<input class="input" id="smsTestOwner" type="text" maxlength="20" placeholder="예: 은호 / 소이 — 비우면 문자 원문에서 자동 감지"></div>' +
      '<div class="row mt8 wrap"><button type="button" class="btn sm primary" data-action="sms-test">인식 테스트</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="exclude">정수기 예시 넣기</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="naver">네이버페이 예시</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="lotte">롯데 즉시결제 예시</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="hyundai">현대 네이버 예시</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="hyundai-check">현대 체크 예시</button>' +
      '<button type="button" class="btn sm" data-action="sms-fill" data-sample="hana6913">하나6913 예시</button></div>' +
      '<div id="smsTestResult" class="mt12"></div>' +
    '</div>';
    return h;
  }

  function settingsExcelHtml() {
    var batches = (store.importBatches || []).slice().reverse();
    var h = '<div class="card mt8"><h3>📤 Excel 백업 내보내기</h3>' +
      '<p class="note mt4 mb8">모든 가계부·분류·자산·카드·예산·고정금액·문자규칙·설정을 시트별 시트로 담은 .xlsx 백업 파일을 내려받습니다(SheetJS, 브라우저에서 생성).</p>' +
      '<div class="row wrap"><button type="button" class="btn primary" data-action="excel-export">Excel 백업 내보내기 (.xlsx)</button>' +
      '<button type="button" class="btn" data-action="excel-template">가져오기 양식(샘플) 다운로드</button></div>' +
    '</div>';

    h += '<div class="card"><h3>📥 Excel 복원 / 가져오기 <span class="muted small">함쓰 전체 기간 Excel 이관</span></h3>' +
      '<p class="note mt4 mb8">SheetJS 로 클라이언트에서 파일을 읽어 <b>컬럼 매핑 → 미리보기 → 일괄 반영</b> 순서로 진행합니다. 파일은 외부로 전송되지 않습니다. 자체 백업 파일과 함쓰 export(날짜·구분·금액·분류·자산/카드·메모 등)를 모두 지원합니다.</p>' +
      '<button type="button" class="btn primary" data-action="excel-import-open">Excel 복원/가져오기 열기</button>' +
      '<details class="mt12"><summary class="small bold" style="cursor:pointer">지원 헤더 · 동작 방식 보기</summary>' +
        '<div class="small ink2 mt8" style="line-height:1.7">' +
          '• 필수: <b>날짜</b>(또는 거래일/사용일), <b>구분</b>(지출/수입/저축), <b>금액</b><br>' +
          '• 선택: 시간, 대분류·소분류(또는 분류), 자산/결제수단, 카드, 가계부, 가맹점/사용처, 태그, 메모<br>' +
          '• 미등록 분류·자산·카드는 옵션에 따라 자동 생성되며, 중복은 ingest_hash(SHA-256)와 같은 날짜·금액·구분으로 검사합니다.<br>' +
          '• 반영은 배치(importBatch) 단위로 기록되어 <b>마지막 가져오기 되돌리기</b>로 전체 취소할 수 있습니다.<br>' +
          '• 설계 상세: 같은 폴더의 EXCEL_IMPORTER_DESIGN.md' +
        '</div>' +
      '</details>' +
    '</div>';

    h += '<div class="card"><h3>가져오기 이력</h3>';
    if (!batches.length) h += '<div class="empty">아직 Excel 로 가져온 이력이 없어요.</div>';
    else {
      h += '<div class="master-list">';
      batches.slice(0, 6).forEach(function (b) {
        h += '<div class="settings-row"><div class="sr-main"><div class="sr-title">' + esc(b.fileName) + ' <span class="badge accent">' + esc(b.source === 'couple_ledger_backup' ? '자체 백업' : '함쓰/외부') + '</span></div>' +
          '<div class="sr-sub">' + esc(String(b.at || '').slice(0, 16).replace('T', ' ')) + ' · 전체 ' + b.rowCount + '행 · 반영 ' + b.inserted + ' · 건너뜀 ' + (b.skipped || 0) + (b.created ? ' · 자동생성 분류 ' + (b.created.categories || 0) + '/자산 ' + (b.created.assets || 0) + '/카드 ' + (b.created.cards || 0) : '') + '</div></div>' +
          '<div class="sr-actions"><button type="button" class="btn xs danger" data-action="import-rollback" data-id="' + esc(b.id) + '">되돌리기</button></div></div>';
      });
      h += '</div>';
    }
    h += '</div>';
    return h;
  }

  // ===========================================================================
  // 16-B. 🔔 알림 — 달력 상단 종 버튼 · 안 읽은 숫자 배지 · 알림 내역 · 실시간
  // ---------------------------------------------------------------------------
  //  * 새 SQL/Edge Function 없이 기존 ledger_transactions 를 그대로 알림 피드로 사용한다.
  //    (수동 입력 · 문자 자동 수신(sms-ingest) · 고정 금액 자동 반영 모두 transactions 에 들어온다)
  //  * 상대방(소이 ↔ 은호)이 등록한 내역 중 엑셀 대량 가져오기(source='excel_import')를 뺀
  //    최근 50건이 피드가 된다. 본인이 등록한 내역은 알림 숫자에 넣지 않는다.
  //  * 등록자 판별: created_by(로그인 계정 UUID → ledger_members) → registrant → ownerOfTxn(카드·계좌·가계부 이름).
  //  * 읽음 상태: ledger_settings.extra.notifReadState(사용자별 readIds·seedUnreadIds·baselineAt)로
  //    동기화하고, 데모·오프라인·extra 미지원 환경에서는 localStorage 로 폴백 저장한다.
  //  * 첫 진입 시 과거 거래가 한꺼번에 안 읽음으로 뜨지 않도록 최근 7일 이내 최신 3건만 초기 안 읽음으로 두고,
  //    기준선(baselineAt) 이후 새로 들어온 상대방 거래가 안 읽음이 된다.
  // ===========================================================================
  var NOTIF_FEED_LIMIT = 50;
  var NOTIF_INITIAL_UNREAD_MAX = 3;
  var NOTIF_SEED_WINDOW_MS = 7 * 24 * 60 * 60 * 1000;
  var NOTIF_READ_IDS_MAX = 300;
  var NOTIF_LOCAL_KEY = 'couple-ledger-notif-read-v1';
  var NOTIF_LOCAL_KEY_DEMO = 'couple-ledger-notif-read-demo-v1';
  var NOTIF_MEM = { root: null, lastExtraJson: null, key: '', known: {}, knownReady: false };

  function notifCurrentUser() {
    var supabase = isSupabaseSession();
    var email = (session && session.email) ? String(session.email).toLowerCase() : '';
    if (store && store.members && store.members.length) {
      if (session && session.userId) {
        var m = store.members.filter(function (x) { return x && x.userId === session.userId; })[0];
        if (m) {
          var n = memberShortName(m.displayName);
          if (n === '소이' || n === '은호') return n;
        }
      }
      if (email) {
        if (/eunho|leeeunho|은호/.test(email)) return '은호';
        if (/soi|leesoi|소이/.test(email)) return '소이';
      }
    } else if (email) {
      if (/eunho|leeeunho|은호/.test(email)) return '은호';
      if (/soi|leesoi|소이/.test(email)) return '소이';
    }
    if (!supabase) return '소이'; // 데모 샌드박스 기본 사용자
    return '';
  }
  function notifUserKey() { return notifCurrentUser(); }
  function notifLocalActor() {
    // 새로 만든 거래에 붙이는 로컬 등록자 표시(DB 의 created_by 는 서버가 auth.uid() 로 채운다)
    if (isSupabaseSession()) return (session && session.userId) ? session.userId : null;
    var me = notifCurrentUser();
    return me ? ('demo:' + me) : null;
  }
  function notifActorOf(t) {
    if (!t) return '공용';
    if (t.createdBy) {
      var cb = String(t.createdBy);
      if (cb.indexOf('demo:') === 0) {
        var dn = memberShortName(cb.slice(5));
        if (dn === '소이' || dn === '은호') return dn;
      }
      var by = memberShortName(memberNameByUserId(t.createdBy));
      if (by === '소이' || by === '은호') return by;
      if (t.createdBy === notifLocalActor()) {
        var meNow = notifCurrentUser();
        if (meNow === '소이' || meNow === '은호') return meNow;
      }
    }
    if (t.registrant) {
      var rg = memberShortName(t.registrant);
      if (rg === '소이' || rg === '은호') return rg;
    }
    var o = ownerOfTxn(t);
    return (o === '소이' || o === '은호') ? o : '공용';
  }
  function notifIsExcluded(t) {
    if (!t) return true;
    var s = String(t.source || 'manual');
    if (s === 'excel_import' || s === 'excel') return true;
    if (t.importBatchId) return true; // 엑셀 일괄 가져오기 배치
    return false;
  }
  function notifTs(t) {
    var v = t && t.createdAt ? Date.parse(t.createdAt) : NaN;
    return isNaN(v) ? 0 : v;
  }
  function notifSortNewest(a, b) {
    var d = notifTs(b) - notifTs(a);
    if (d) return d;
    var da = String(a && a.date || ''), db = String(b && b.date || '');
    if (da !== db) return da < db ? 1 : -1;
    var ta = String(a && a.time || ''), tb = String(b && b.time || '');
    if (ta !== tb) return ta < tb ? 1 : -1;
    var ia = String(a && a.id || ''), ib = String(b && b.id || '');
    return ia < ib ? 1 : (ia > ib ? -1 : 0);
  }
  function notifCandidates() {
    if (!store || !store.transactions) return [];
    var me = notifCurrentUser();
    if (!me) return [];
    var out = [];
    store.transactions.forEach(function (t) {
      if (!t || !t.id || notifIsExcluded(t)) return;
      var actor = notifActorOf(t);
      if (actor !== '소이' && actor !== '은호') return; // 공용(등록자 불명)은 알림에서 제외
      if (actor === me) return; // 본인 등록 건은 알림에 포함하지 않는다
      out.push(t);
    });
    return out;
  }
  function notifLocalKey() { return isSupabaseSession() ? NOTIF_LOCAL_KEY : NOTIF_LOCAL_KEY_DEMO; }
  function notifLocalLoad() {
    try {
      var raw = JSON.parse(localStorage.getItem(notifLocalKey()) || 'null');
      if (raw && typeof raw === 'object' && !Array.isArray(raw) && raw.users && typeof raw.users === 'object' && !Array.isArray(raw.users)) return raw;
    } catch (e) { /* ignore */ }
    return null;
  }
  function notifLocalSave(root) {
    try { localStorage.setItem(notifLocalKey(), JSON.stringify(root || { version: 1, users: {} })); } catch (e) { /* ignore */ }
  }
  function notifRootFromExtra() {
    if (!store || !store.settings || !store.settings.extra) return null;
    var nr = store.settings.extra.notifReadState;
    if (nr && typeof nr === 'object' && !Array.isArray(nr) && nr.users && typeof nr.users === 'object' && !Array.isArray(nr.users)) return nr;
    return null;
  }
  function notifRoot() {
    if (!NOTIF_MEM.root) {
      var fromExtra = notifRootFromExtra();
      if (fromExtra) {
        NOTIF_MEM.root = deepCopy(fromExtra);
        NOTIF_MEM.lastExtraJson = JSON.stringify(fromExtra);
        notifLocalSave(NOTIF_MEM.root);
      } else {
        var local = notifLocalLoad();
        NOTIF_MEM.root = local || { version: 1, users: {} };
        NOTIF_MEM.lastExtraJson = null;
      }
    } else {
      // 다른 기기에서 ledger_settings.extra.notifReadState 를 바꿨으면(읽음 처리 동기화) 그 값을 따른다
      var fe = notifRootFromExtra();
      if (fe) {
        var fj = JSON.stringify(fe);
        if (fj !== NOTIF_MEM.lastExtraJson) {
          NOTIF_MEM.root = deepCopy(fe);
          NOTIF_MEM.lastExtraJson = fj;
          notifLocalSave(NOTIF_MEM.root);
        }
      }
    }
    if (!NOTIF_MEM.root.users || typeof NOTIF_MEM.root.users !== 'object' || Array.isArray(NOTIF_MEM.root.users)) NOTIF_MEM.root.users = {};
    return NOTIF_MEM.root;
  }
  function notifUserState(create) {
    var root = notifRoot();
    var key = notifUserKey();
    if (!key) return null;
    var st = root.users[key];
    if (!st || typeof st !== 'object' || Array.isArray(st)) {
      if (!create) return { seeded: false, readIds: [], seedUnreadIds: [], baselineAt: null };
      st = root.users[key] = { seeded: false, readIds: [], seedUnreadIds: [], baselineAt: null };
    }
    if (!Array.isArray(st.readIds)) st.readIds = [];
    if (!Array.isArray(st.seedUnreadIds)) st.seedUnreadIds = [];
    return st;
  }
  function notifIsUnread(t, st) {
    if (!t || !t.id || !st || !st.seeded) return false;
    if ((st.readIds || []).indexOf(t.id) >= 0) return false;
    if ((st.seedUnreadIds || []).indexOf(t.id) >= 0) return true;
    if (!st.baselineAt) return true;
    var base = Date.parse(st.baselineAt);
    if (isNaN(base)) return true;
    var ts = notifTs(t);
    if (!ts) return false;
    return ts > base;
  }
  function notifEnsureInit() {
    if (!store) return null;
    var key = notifUserKey();
    if (!key) return null;
    var st = notifUserState(true);
    if (!st) return null;
    if (!st.seeded) {
      var cands = notifCandidates().slice().sort(notifSortNewest);
      var maxTs = 0;
      cands.forEach(function (t) { var ts = notifTs(t); if (ts > maxTs) maxTs = ts; });
      var nowTs = Date.now();
      var recent = cands.filter(function (t) { var ts = notifTs(t); return ts && (nowTs - ts) <= NOTIF_SEED_WINDOW_MS; });
      st.seedUnreadIds = recent.slice(0, NOTIF_INITIAL_UNREAD_MAX).map(function (t) { return t.id; });
      st.readIds = [];
      st.baselineAt = maxTs ? new Date(maxTs).toISOString() : null;
      st.seeded = true;
      // 최초 기준선은 기기 로컬에만 조용히 저장한다(불필요한 DB 쓰기·기존 설정 덮어쓰기 방지).
      // 실제 읽음 처리를 하면 ledger_settings.extra.notifReadState 로 동기화된다.
      notifLocalSave(notifRoot());
    }
    if (!NOTIF_MEM.knownReady || NOTIF_MEM.key !== key) {
      NOTIF_MEM.known = {};
      notifCandidates().forEach(function (t) { NOTIF_MEM.known[t.id] = true; });
      NOTIF_MEM.knownReady = true;
      NOTIF_MEM.key = key;
    }
    return st;
  }
  function notifResetSession() {
    NOTIF_MEM = { root: null, lastExtraJson: null, key: '', known: {}, knownReady: false };
  }
  function notifPersistRoot() {
    var root = notifRoot();
    if (!root) return;
    Object.keys(root.users || {}).forEach(function (k) {
      var s = root.users[k];
      if (s && Array.isArray(s.readIds) && s.readIds.length > NOTIF_READ_IDS_MAX) {
        s.readIds = s.readIds.slice(s.readIds.length - NOTIF_READ_IDS_MAX);
      }
    });
    notifLocalSave(root);
    if (isSupabaseSession() && store && store.settings) {
      var ex = settingsExtra();
      ex.notifReadState = deepCopy(root);
      NOTIF_MEM.lastExtraJson = JSON.stringify(ex.notifReadState);
      saveSettingsExtra();
      persist();
    }
  }
  function notifKindLabel(t) {
    var base = (t && KIND_LABEL[t.kind]) || '내역';
    if (t && t.source === 'recurring') return '고정 ' + base;
    if (t && t.source === 'sms') return '문자 ' + base;
    return base;
  }
  function notifTimeLabel(t) {
    var d = t && t.createdAt ? new Date(t.createdAt) : null;
    if (!d || isNaN(d.getTime())) {
      if (t && t.date) { var p = String(t.date).split('-'); return Number(p[1]) + '/' + Number(p[2]); }
      return '';
    }
    var now = new Date();
    var diff = Math.max(0, now.getTime() - d.getTime());
    if (diff < 60 * 1000) return '방금 전';
    if (diff < 60 * 60 * 1000) return Math.floor(diff / 60000) + '분 전';
    if (ymd(now) === ymd(d)) return '오늘 ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
    if (ymd(addDays(now, -1)) === ymd(d)) return '어제 ' + pad2(d.getHours()) + ':' + pad2(d.getMinutes());
    if (d.getFullYear() === now.getFullYear()) return (d.getMonth() + 1) + '/' + d.getDate();
    return d.getFullYear() + '.' + (d.getMonth() + 1) + '.' + d.getDate();
  }
  function notifBadgeText(n) { return n > 99 ? '99+' : String(n); }
  function notifFeed() {
    notifEnsureInit();
    var st = notifUserState(false);
    return notifCandidates().slice().sort(notifSortNewest).slice(0, NOTIF_FEED_LIMIT).map(function (t) {
      return { t: t, actor: notifActorOf(t), unread: notifIsUnread(t, st), kindLabel: notifKindLabel(t), timeLabel: notifTimeLabel(t) };
    });
  }
  function notifUnreadCount() {
    notifEnsureInit();
    var st = notifUserState(false);
    if (!st || !st.seeded) return 0;
    var n = 0;
    notifCandidates().forEach(function (t) { if (notifIsUnread(t, st)) n += 1; });
    return n;
  }
  function notifBellHtml() {
    var n = notifUnreadCount();
    var badge = n ? '<span class="notif-badge" id="notifBadge" data-count="' + n + '">' + notifBadgeText(n) + '</span>' : '';
    return '<button type="button" class="notif-btn' + (n ? ' has-unread' : '') + '" id="headerNotifBtn" data-action="notif-open" aria-label="알림' + (n ? ' (안 읽음 ' + n + '건)' : '') + '" title="알림">' +
      '<span class="ic">' + svgIcon('bell') + '</span>' + badge + '</button>';
  }
  function notifItemHtml(it) {
    var t = it.t;
    var amtCls = t.kind === 'income' ? ' inc' : (t.kind === 'expense' ? ' exp' : '');
    var amtTxt = (t.kind === 'income' ? '+' : (t.kind === 'expense' ? '−' : '')) + fmtWon(t.amount);
    var catTxt = t.categoryId ? catLabel(t.categoryId) : '';
    var meta = bookName(t.bookId) + (catTxt ? ' · ' + catTxt : '');
    return '<button type="button" class="notif-item' + (it.unread ? ' unread' : '') + '" data-action="notif-item" data-id="' + esc(t.id) + '" data-unread="' + (it.unread ? '1' : '0') + '">' +
      '<span class="notif-dot" aria-hidden="true"></span>' +
      '<span class="notif-main">' +
        '<span class="notif-line1"><span class="notif-actor">' + esc(it.actor) + '</span><span class="notif-kind">' + esc(it.kindLabel) + '</span><span class="notif-times">' + esc(it.timeLabel) + '</span></span>' +
        '<span class="notif-title-row"><span class="notif-title">' + esc(txnTitle(t)) + '</span><span class="notif-amount' + amtCls + '">' + esc(amtTxt) + '</span></span>' +
        '<span class="notif-meta">' + esc(meta) + '</span>' +
      '</span>' +
    '</button>';
  }
  function openNotifSheet() {
    if (!store) return;
    notifEnsureInit();
    var feed = notifFeed();
    var unread = notifUnreadCount();
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" id="notifSheet" role="dialog" aria-modal="true" aria-label="알림">' +
      '<div class="notif-head">' +
        '<div class="notif-head-title"><h2>알림</h2>' +
          '<span class="notif-head-count' + (unread ? '' : ' zero') + '" id="notifHeadCount">안 읽음 ' + unread + '</span></div>' +
        '<div class="notif-head-tools">' +
          '<button type="button" class="btn xs" id="notifReadAllBtn" data-action="notif-read-all"' + (unread ? '' : ' disabled') + '>모두 읽음</button>' +
          '<button class="modal-close" type="button" data-action="modal-close" aria-label="닫기">✕</button>' +
        '</div>' +
      '</div>';
    if (!feed.length) {
      h += '<div class="empty notif-empty">새 알림이 없어요.</div>';
    } else {
      h += '<div class="notif-list" role="list">';
      feed.forEach(function (it) { h += notifItemHtml(it); });
      h += '</div>';
    }
    h += '<p class="notif-foot-note">앱을 열어 둔 동안 실시간으로 알림이 업데이트돼요.</p>';
    h += '</div></div>';
    openModal(h);
  }
  function notifMarkRead(ids) {
    var st = notifUserState(true);
    if (!st) return;
    (ids || []).forEach(function (id) { if (id && st.readIds.indexOf(id) < 0) st.readIds.push(id); });
    st.seedUnreadIds = (st.seedUnreadIds || []).filter(function (id) { return st.readIds.indexOf(id) < 0; });
    notifPersistRoot();
  }
  function notifReadAll() {
    var st = notifUserState(true);
    if (!st) return;
    notifCandidates().forEach(function (t) {
      if (notifIsUnread(t, st) && st.readIds.indexOf(t.id) < 0) st.readIds.push(t.id);
    });
    st.seedUnreadIds = (st.seedUnreadIds || []).filter(function (id) { return st.readIds.indexOf(id) < 0; });
    notifPersistRoot();
  }
  function notifOpenItem(id) {
    var t = txnById(id);
    if (!t) { openNotifSheet(); return; }
    notifMarkRead([id]);
    closeModal();
    if (!isAllBooks(ui.bookId) && bookById(t.bookId)) { ui.bookId = t.bookId; saveUiBook(ui.bookId); }
    var dm = String(t.date || '').slice(0, 7);
    if (dm) ui.month = dm;
    ui.selectedDate = t.date || ui.selectedDate;
    ui.dailyDate = ui.selectedDate;
    ui.dayEdit = false;
    ui.catDrill = null;
    ui.settleDrill = null;
    resetSelection();
    ui.view = 'calendar';
    renderApp();
    window.scrollTo(0, 0);
    openTxnModal({ txnId: id });
  }
  function notifAfterStoreChange() {
    if (!store || ui.screen !== 'app') return false;
    var st = notifEnsureInit();
    if (!st || !NOTIF_MEM.knownReady || NOTIF_MEM.key !== notifUserKey()) return false;
    var fresh = [];
    notifCandidates().forEach(function (t) {
      if (!NOTIF_MEM.known[t.id]) {
        NOTIF_MEM.known[t.id] = true;
        fresh.push(t);
      }
    });
    if (!fresh.length) return false;
    fresh.sort(notifSortNewest);
    var t0 = fresh[0];
    var actor = notifActorOf(t0);
    var amtTxt = (t0.kind === 'income' ? '+' : (t0.kind === 'expense' ? '−' : '')) + fmtWon(t0.amount);
    toast('🔔 ' + actor + ' 님 새 내역 · ' + notifKindLabel(t0) + ' ' + txnTitle(t0) + ' ' + amtTxt, 'ok');
    return true;
  }

  // ===========================================================================
  // 17. 앱 렌더 진입점
  // ===========================================================================
  function renderApp() {
    if (!store) store = isSupabaseSession() ? { version: 1, settings: { householdName: '우리 가계부', monthStartDay: 1, weekStartDow: 0, currency: 'KRW' }, books: [], categories: [], assets: [], cards: [], transactions: [], budgets: [], recurring: [], smsRules: [], todos: [], memos: [], importBatches: [], members: [] } : loadStore();
    if (ui.screen !== 'app') return;
    renderSidebar();
    renderTopbar();
    renderBottomNav();
    renderSummary();
    renderView();
    if (ui.view === 'tags') {
      try { initReportCarousels(); } catch (e) { /* ignore */ }
      // 가로 스크롤 차트(12개월·전체 등)는 처음엔 최근 달(오른쪽 끝)이 보이게, 이후엔 저장한 위치를 유지
      try {
        var ctScs = document.querySelectorAll('.ct-chart-scroll');
        for (var cti = 0; cti < ctScs.length; cti++) {
          var cts = ctScs[cti];
          var ctb = cts.closest ? cts.closest('.tag-report-block') : null;
          var ctr = ctb ? ctb.dataset.reportId : '';
          if (ui.ctChartScroll && typeof ui.ctChartScroll[ctr] === 'number') cts.scrollLeft = ui.ctChartScroll[ctr];
          else cts.scrollLeft = cts.scrollWidth;
        }
      } catch (e) { /* ignore */ }
    }
    document.title = (store.settings.householdName || '우리 가계부') + ' · ' + (isAllBooks(ui.bookId) || bookById(ui.bookId) ? bookName(ui.bookId) : '');
  }

  function renderView() {
    var root = byId('viewRoot');
    var v = ui.view;
    if (v === 'calendar') root.innerHTML = viewCalendar();
    else if (v === 'daily') root.innerHTML = viewDaily();
    else if (v === 'search') { root.innerHTML = viewSearch(); renderSearchResults(); }
    else if (v === 'assets') root.innerHTML = viewAssets();
    else if (v === 'cards') root.innerHTML = viewCards();
    else if (v === 'budgets') root.innerHTML = viewBudgets();
    else if (v === 'stats') root.innerHTML = viewStats();
    else if (v === 'tags') root.innerHTML = viewTags();
    else if (v === 'settings') root.innerHTML = viewSettings();
    else root.innerHTML = viewCalendar();
  }

  function navigate(view) {
    ui.catDrill = null;
    ui.settleDrill = null;
    closeModal();
    resetSelection();
    ui.view = view;
    if (view === 'settings') ui.settingsTab = '';
    renderApp();
    window.scrollTo(0, 0);
  }

  function openMenuSheet() {
    function btn(v, ic, label) {
      return '<button type="button" data-action="nav" data-view="' + v + '">' + ic + ' ' + label + '</button>';
    }
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead('전체 메뉴') +
        '<div class="sheet-group-title">기록</div><div class="sheet-grid">' + btn('calendar', '📅', '달력') + btn('daily', '📋', '일일 내역') + btn('search', '🔎', '검색') + '</div>' +
        '<div class="sheet-group-title">자산과 계획</div><div class="sheet-grid">' + btn('assets', '🏦', '자산') + btn('cards', '💳', '카드') + btn('budgets', '🎯', '예산') + '</div>' +
        '<div class="sheet-group-title">분석</div><div class="sheet-grid">' + btn('stats', '📊', '통계') + btn('tags', '🏷️', '보고서') + '</div>' +
        '<div class="sheet-group-title">관리</div><div class="sheet-grid">' + btn('settings', '⚙️', '설정 · 관리') + '</div>' +
        '<p class="note mt12">설정 안에서 기준정보 · 분류·태그·자산·카드 · 고정 금액 · 문자 규칙 · Excel 백업을 관리합니다.</p>' +
      '</div></div>'
    );
  }

  // ===========================================================================
  // 18. 모달 폼: 거래 / TODO / 메모
  // ===========================================================================
  function categoryOptionsHtml(selectedId) {
    // 모든 분류를 넣고 data-kind 에 '화면 기준 구분'(저축 대분류·kind='transfer' → 'transfer')을 적는다.
    // 폼의 종류(지출/수입/저축)에 맞는 옵션만 남기고 나머지는 숨긴다(syncTxnForm · updateEntryKindUi).
    var list = store.categories.filter(function (c) { return c && c.active !== false; });
    var byParent = categoryGroupsMap(list);
    var parents = categoryParentOrder(list);
    var h = '<option value="">분류 없음</option>';
    parents.forEach(function (p) {
      h += '<optgroup label="' + esc(p) + '">';
      byParent[p].slice().sort(categorySortCmp).forEach(function (c) {
        h += '<option value="' + esc(c.id) + '" data-kind="' + esc(catEffectiveKind(c)) + '"' + (c.id === selectedId ? ' selected' : '') + '>' + esc(PARENT_EMOJI[p] || '📌') + ' ' + esc(c.name) + '</option>';
      });
      h += '</optgroup>';
    });
    return h;
  }
  function assetOptionsHtml(selectedId, placeholder) {
    return optionsHtml(store.assets.map(function (a) { return [a.id, a.name]; }), selectedId, placeholder);
  }
  function cardOptionsHtml(selectedId) {
    return optionsHtml(store.cards.filter(function (c) { return c.active !== false; }).map(function (c) { return [c.id, c.name]; }), selectedId, '카드 없음');
  }
  function bookOptionsHtml(selectedId) {
    return optionsHtml(store.books.slice().sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); }).map(function (b) { return [b.id, displayBookName(b)]; }), selectedId);
  }

  // ===========================================================================
  // 18-A. 분류 · 카드 2단 선택 팝업 (링크 7) + 카드 이름 직접입력
  // ===========================================================================
  function findCardByName(name) {
    var nk = normKey(name);
    if (!nk) return null;
    return store.cards.filter(function (c) { return c.active !== false && normKey(c.name) === nk; })[0] || null;
  }
  function pickerCategoryGroups(kind) {
    var list = store.categories.filter(function (c) {
      if (!c || c.active === false) return false;
      // 저축(kind='transfer')을 고른 경우에는 저축 대분류(상조·청약·적금…)만, 그 외에는 저축 분류를 제외하고 보여 준다.
      if (kind === 'transfer') return isSavingsCategory(c) && (catEffectiveKind(c) === 'transfer' || c.kind === 'both');
      if (isSavingsCategory(c)) return false;
      if (!kind) return true;
      return c.kind === kind || c.kind === 'both';
    });
    var byParent = categoryGroupsMap(list);
    return categoryParentOrder(list).map(function (p) {
      return {
        key: p, label: p,
        items: byParent[p].slice().sort(categorySortCmp).map(function (c) {
          return { key: c.id, value: c.id, name: c.name, group: p, kind: c.kind, emoji: PARENT_EMOJI[p] || '📌' };
        })
      };
    });
  }
  function pickerCardGroups() {
    var fixed = {
      '은호': ['은호네이버', '은호에너지', '은호현백', '은호롯데', '은호삼성', '은호행복', '현대체크', '은호국민'],
      '소이': ['소이네이버', '소이Z워크', '모임카드', '소이삼성'],
      '이체': ['이체']
    };
    var cards = store.cards.filter(function (c) { return c.active !== false; });
    return ['은호', '소이', '이체'].map(function (owner) {
      var seen = {}, items = [];
      // 1) 등록된 카드부터 store.cards 순서(카드 관리 ↑↓ 순서)대로
      cards.forEach(function (c) {
        if (seen[normKey(c.name)]) return;
        var guess = '';
        if (/은호/.test(c.name) || c.defaultBookId === BOOK_EUNHO) guess = '은호';
        else if (/소이/.test(c.name) || c.defaultBookId === BOOK_SOI) guess = '소이';
        else if (/이체/.test(c.name)) guess = '이체';
        if (guess === owner) { items.push({ key: c.name, value: c.id, name: c.name, group: owner, cardId: c.id }); seen[normKey(c.name)] = true; }
      });
      // 2) 아직 등록되지 않은 고정 빠른 선택 카드
      fixed[owner].forEach(function (name) {
        if (seen[normKey(name)]) return;
        var c = findCardByName(name);
        items.push({ key: name, value: c ? c.id : ('newcard:' + name), name: name, group: owner, cardId: c ? c.id : null });
        seen[normKey(name)] = true;
      });
      return { key: owner, label: owner, items: items };
    });
  }
  function pickerAssetGroups() {
    var grouped = {};
    store.assets.filter(function (a) { return a && a.active !== false; }).slice()
      .sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0) || String(a.name).localeCompare(String(b.name)); })
      .forEach(function (a) {
        var g = a.type && ASSET_TYPE_LABEL[a.type] ? a.type : 'other';
        (grouped[g] = grouped[g] || []).push({ key: a.id, value: a.id, name: a.name, group: ASSET_TYPE_LABEL[g] || '기타', assetId: a.id, institution: a.institution || '' });
      });
    var groups = [];
    Object.keys(ASSET_TYPE_LABEL).forEach(function (k) {
      if (grouped[k] && grouped[k].length) groups.push({ key: k, label: ASSET_TYPE_LABEL[k], items: grouped[k] });
    });
    return [{ key: 'none', label: '선택 없음', items: [{ key: '__none__', value: '__none__', name: '자산 없음', group: '선택 없음', assetId: null }] }].concat(groups);
  }
  function pickerAllGroups() {
    if (!txPicker) return [];
    var form = byId(txPicker.formId);
    var kind = '';
    if (txPicker.type === 'category' && form) {
      var kin = form.querySelector('input[name="kind"]');
      kind = kin ? kin.value : '';
    }
    if (txPicker.type === 'category') return pickerCategoryGroups(kind);
    if (txPicker.type === 'asset') return pickerAssetGroups();
    return pickerCardGroups();
  }
  function pickerFavKey(item) { return txPicker && txPicker.type === 'category' ? item.value : item.name; }
  function pickerFormCategoryKind() {
    if (!txPicker) return '';
    var form = byId(txPicker.formId);
    if (!form) return '';
    var kin = form.querySelector('input[name="kind"]');
    return kin ? kin.value : '';
  }
  function movePickerCategoryGroup(dir, groupKey) {
    if (!txPicker || txPicker.type !== 'category') return false;
    var groups = pickerCategoryGroups(pickerFormCategoryKind());
    var keys = groups.map(function (g) { return g.key; });
    var baseKey = groupKey || txPicker.group;
    if (keys.indexOf(baseKey) < 0) return false;
    txPicker.group = baseKey;
    return moveCategoryGroup(baseKey, dir, keys);
  }
  function movePickerCategoryItem(catId, dir) {
    if (!txPicker || txPicker.type !== 'category') return false;
    return moveCategoryItem(catId, dir, pickerFormCategoryKind());
  }
  function pickerCatAddFormHtml() {
    var parentList = store.categories.filter(function (c) { return c && c.active !== false; });
    var parents = categoryParentOrder(parentList);
    var curGroup = txPicker && txPicker.group && txPicker.group !== 'fav' && parents.indexOf(txPicker.group) >= 0 ? txPicker.group : '';
    return '<div class="picker-cat-add-form" id="pickerCatAddForm">' +
      '<div class="field"><label>그룹 선택</label><select class="select" id="pickerCatAddGroup">' +
        parents.map(function (p) { return '<option value="' + esc(p) + '"' + (p === curGroup ? ' selected' : '') + '>' + esc(p) + '</option>'; }).join('') +
      '</select></div>' +
      '<div class="field"><label>또는 새 그룹 이름</label><input type="text" class="input" id="pickerCatAddNewGroup" maxlength="40" placeholder="예: 반려동물" autocomplete="off"></div>' +
      '<div class="field"><label>분류 이름</label><input type="text" class="input" id="pickerCatAddName" maxlength="40" placeholder="예: 사료·용품" autocomplete="off"></div>' +
      '<div class="field"><label>구분</label><select class="select" id="pickerCatAddKind"><option value="expense">지출</option><option value="income">수입</option><option value="transfer">저축</option></select></div>' +
      '<div class="row"><button type="button" class="btn sm" data-action="picker-cat-add-cancel">취소</button><button type="button" class="btn sm primary" data-action="picker-cat-add-save">저장</button></div>' +
    '</div>';
  }
  function openTxPicker(type, form) {
    if (!form) return;
    if (document.activeElement && document.activeElement.blur) { try { document.activeElement.blur(); } catch (e) { /* ignore */ } }
    if (!form.id) form.id = 'txFormAuto';
    var selName = type === 'category' ? 'categoryId' : type === 'asset' ? 'assetId' : 'cardId';
    var sel = form.querySelector('select[name="' + selName + '"]');
    txPicker = { type: type, formId: form.id, selected: sel ? sel.value : '', group: 'fav', edit: false, directOpen: false, directValue: '', catAddOpen: false };
    var ex = byId('txPickerBackdrop');
    if (ex) ex.remove();
    var wrap = document.createElement('div');
    wrap.id = 'txPickerBackdrop';
    wrap.className = 'modal-backdrop picker-backdrop';
    wrap.setAttribute('data-action', 'picker-close');
    wrap.innerHTML = '<div class="modal picker-modal" id="txPickerModal" role="dialog" aria-modal="true" data-picker="' + esc(type) + '"></div>';
    byId('modalRoot').appendChild(wrap);
    renderTxPicker();
  }
  function closeTxPicker() {
    var ex = byId('txPickerBackdrop');
    if (ex) ex.remove();
    txPicker = null;
  }
  function renderTxPicker() {
    var el = byId('txPickerModal');
    if (!el || !txPicker) return;
    // 스크롤 위치 보존 — innerHTML 재렌더링 시 좌측 그룹/우측 항목 목록이 맨 위로 튀지 않도록 복원
    var prevGroupsEl = el.querySelector('.picker-groups');
    var prevItemsEl = el.querySelector('.picker-items-wrap');
    var prevGroupsScroll = prevGroupsEl ? prevGroupsEl.scrollTop : 0;
    var prevItemsScroll = prevItemsEl ? prevItemsEl.scrollTop : 0;
    var groups = pickerAllGroups();
    var allItems = [];
    groups.forEach(function (g) { g.items.forEach(function (it) { allItems.push(it); }); });
    var favItems = allItems.filter(function (it) { return pickerFavHas(txPicker.type, pickerFavKey(it)); });
    var tabs = [{ key: 'fav', label: '즐겨찾기', items: favItems }].concat(groups);
    var cur = tabs.filter(function (g) { return g.key === txPicker.group; })[0] || tabs[0];
    txPicker.group = cur.key;
    var groupKeys = groups.map(function (g) { return g.key; });
    var title = txPicker.type === 'category' ? '분류 선택' : txPicker.type === 'asset' ? '자산 선택' : '카드 선택';
    var h = '<div class="picker-head"><h2>' + title + '</h2><button type="button" class="modal-close" data-action="picker-close" aria-label="닫기">✕</button></div>';
    if (txPicker.type === 'card' && txPicker.directOpen) {
      h += '<div class="picker-direct-bar"><input type="text" class="input" id="pickerDirectInput" name="pickerDirectName" maxlength="40" placeholder="카드 이름 직접 입력" autocomplete="off" value="' + esc(txPicker.directValue || '') + '"><button type="button" class="btn sm primary" data-action="picker-direct-apply">확인</button></div>';
    }
    h += '<div class="picker-body">';
    h += '<div class="picker-groups" role="tablist" aria-label="' + title + ' 그룹">';
    tabs.forEach(function (g) {
      var btnHtml = '<button type="button" class="picker-group-btn' + (g.key === cur.key ? ' active' : '') + '" role="tab" aria-selected="' + (g.key === cur.key ? 'true' : 'false') + '" data-action="picker-group" data-group="' + esc(g.key) + '">' + (g.key === 'fav' ? '⭐ ' : '') + esc(g.label) + '</button>';
      var canMove = txPicker.edit && txPicker.type === 'category' && g.key !== 'fav';
      if (canMove) {
        var gi = groupKeys.indexOf(g.key);
        h += '<div class="picker-group-item">' + btnHtml +
          '<span class="picker-group-tools">' +
            '<button type="button" class="picker-order-btn" data-action="picker-group-up" data-group="' + esc(g.key) + '"' + (gi <= 0 ? ' disabled' : '') + ' aria-label="그룹 위로">↑</button>' +
            '<button type="button" class="picker-order-btn" data-action="picker-group-down" data-group="' + esc(g.key) + '"' + (gi < 0 || gi >= groups.length - 1 ? ' disabled' : '') + ' aria-label="그룹 아래로">↓</button>' +
          '</span>' +
        '</div>';
      } else {
        h += btnHtml;
      }
    });
    h += '</div>';
    h += '<div class="picker-items-wrap">';
    if (txPicker.edit) h += '<div class="picker-edit-hint">' + (txPicker.type === 'category' ? '⭐ 즐겨찾기 · ↑↓ 로 그룹/분류 순서 변경' : '⭐ 를 눌러 즐겨찾기에 추가·해제하세요') + '</div>';
    if (txPicker.edit && txPicker.type === 'category') {
      h += '<button type="button" class="btn sm primary picker-cat-add-btn" data-action="picker-cat-add">＋ 분류 추가</button>';
      if (txPicker.catAddOpen) h += pickerCatAddFormHtml();
    }
    if (!cur.items.length) {
      h += '<div class="picker-empty">' + (cur.key === 'fav' ? '⭐ 북마크를 눌러 즐겨찾기에 추가해 보세요.' : '항목이 없습니다.') + '</div>';
    } else {
      h += '<div class="picker-grid">';
      cur.items.forEach(function (it, idxIt) {
        var fav = pickerFavHas(txPicker.type, pickerFavKey(it));
        var sel = txPicker.selected && txPicker.selected === it.value;
        var pill = txPicker.type === 'category' ? (it.kind === 'income' ? '수입' : '지출') : txPicker.type === 'asset' ? '자산' : '카드';
        var nm = txPicker.type === 'category' ? (it.emoji + ' ' + it.name) : it.name;
        var canItemMove = txPicker.edit && txPicker.type === 'category' && cur.key !== 'fav';
        h += '<div class="pick-card' + (sel ? ' sel' : '') + '" role="button" tabindex="0" data-action="picker-pick" data-value="' + esc(it.value) + '" aria-pressed="' + (sel ? 'true' : 'false') + '">' +
          '<div class="pick-card-top">' +
            '<button type="button" class="pick-star' + (fav ? ' on' : '') + '" data-action="picker-fav" data-key="' + esc(pickerFavKey(it)) + '" aria-label="즐겨찾기" aria-pressed="' + (fav ? 'true' : 'false') + '">' + (fav ? '★' : '☆') + '</button>' +
            '<span class="pick-group-name">' + esc(it.group) + '</span>' +
            '<span class="pick-pill">' + pill + '</span>' +
          '</div>' +
          '<div class="pick-card-name">' + esc(nm) + '</div>' +
          (canItemMove ? '<div class="pick-order-tools">' +
            '<button type="button" class="pick-order-btn" data-action="picker-item-up" data-id="' + esc(it.value) + '"' + (idxIt === 0 ? ' disabled' : '') + ' aria-label="분류 위로">↑</button>' +
            '<button type="button" class="pick-order-btn" data-action="picker-item-down" data-id="' + esc(it.value) + '"' + (idxIt === cur.items.length - 1 ? ' disabled' : '') + ' aria-label="분류 아래로">↓</button>' +
          '</div>' : '') +
        '</div>';
      });
      h += '</div>';
    }
    h += '</div></div>';
    h += '<div class="picker-foot">';
    h += '<div class="row"><button type="button" class="btn sm" data-action="picker-edit">' + (txPicker.edit ? '편집 중' : '편집') + '</button>' + (txPicker.type === 'card' ? '<button type="button" class="btn sm' + (txPicker.directOpen ? ' primary' : '') + '" data-action="picker-direct">직접 입력</button>' : '') + '</div>';
    h += '<button type="button" class="btn primary picker-done" data-action="picker-done"' + (txPicker.selected ? '' : ' disabled') + '>선택 완료</button>';
    h += '</div>';
    el.innerHTML = h;
    el.classList.toggle('edit-mode', !!txPicker.edit);
    var nextGroupsEl = el.querySelector('.picker-groups');
    var nextItemsEl = el.querySelector('.picker-items-wrap');
    if (nextGroupsEl) nextGroupsEl.scrollTop = prevGroupsScroll;
    if (nextItemsEl) nextItemsEl.scrollTop = (txPicker.renderedGroup !== cur.key) ? 0 : prevItemsScroll;
    txPicker.renderedGroup = cur.key;
  }
  function syncTxFieldLabels(form) {
    if (!form) return;
    var catBtn = form.querySelector('.tx-pick-field[data-picker="category"]');
    if (catBtn) {
      var catSel = form.querySelector('select[name="categoryId"]');
      var lbl = catBtn.querySelector('.tx-pick-label');
      if (lbl) {
        var c = catSel && catSel.value ? catById(catSel.value) : null;
        var kindInpL = form.querySelector('input[name="kind"]');
        var defLbl = (kindInpL && kindInpL.value === 'transfer') ? '저축 분류 선택' : '분류 선택';
        lbl.textContent = c ? ((PARENT_EMOJI[c.parent] || '📌') + ' ' + c.parent + ' · ' + c.name) : defLbl;
      }
    }
    var cardBtn = form.querySelector('.tx-pick-field[data-picker="card"]');
    if (cardBtn) {
      var cardSel = form.querySelector('select[name="cardId"]');
      var cardNm = form.querySelector('input[name="cardName"]');
      var clbl = cardBtn.querySelector('.tx-pick-label');
      var cName = '';
      if (cardNm && cardNm.value) cName = String(cardNm.value).trim();
      else if (cardSel && cardSel.value) {
        if (cardSel.value.indexOf('newcard:') === 0) cName = cardSel.value.slice(8);
        else { var cObj = cardById(cardSel.value); cName = cObj ? cObj.name : ''; }
      }
      if (clbl) clbl.textContent = cName || '카드 선택';
    }
    var assetBtn = form.querySelector('.tx-pick-field[data-picker="asset"]');
    if (assetBtn) {
      var assetSel = form.querySelector('select[name="assetId"]');
      var albl = assetBtn.querySelector('.tx-pick-label');
      var aObj = assetSel && assetSel.value ? assetById(assetSel.value) : null;
      if (albl) albl.textContent = aObj ? aObj.name : (assetBtn.getAttribute('data-placeholder') || '자산 없음');
    }
    var bookSel = form.querySelector('select[name="bookId"]');
    if (bookSel) {
      var qbs = form.querySelectorAll('.tx-qb');
      for (var i = 0; i < qbs.length; i++) qbs[i].classList.toggle('active', qbs[i].getAttribute('data-book') === bookSel.value);
    }
  }
  function syncCardNameInput(form) {
    if (!form) return;
    var inp = form.querySelector('input[name="cardName"]');
    var sel = form.querySelector('select[name="cardId"]');
    if (!inp || !sel) return;
    var name = String(inp.value || '').trim();
    if (!name) { sel.value = ''; return; }
    var c = findCardByName(name);
    if (c) {
      sel.value = c.id;
    } else {
      var isNew = name.indexOf('newcard:') === 0;
      sel.value = '';
    }
  }
  function applyPickerSelection() {
    if (!txPicker) return;
    var form = byId(txPicker.formId);
    if (!form) return;
    var val = txPicker.selected || '';
    if (txPicker.type === 'category') {
      var csel = form.querySelector('select[name="categoryId"]');
      if (csel) csel.value = val;
      var kindInp = form.querySelector('input[name="kind"]');
      applyKindToCategoryField(form, kindInp ? kindInp.value : 'expense');
      updateFavActive(form);
    } else if (txPicker.type === 'asset') {
      var asel = form.querySelector('select[name="assetId"]');
      if (asel) asel.value = (val && val !== '__none__') ? val : '';
    } else {
      var ksel = form.querySelector('select[name="cardId"]');
      var nmInput = form.querySelector('input[name="cardName"]');
      var pickName = '';
      var directOnly = !!(val && val.indexOf('direct:') === 0);
      if (directOnly) {
        pickName = val.slice(7);
      } else if (val && val.indexOf('newcard:') === 0) {
        pickName = val.slice(8);
        if (ksel && !ksel.querySelector('option[value="' + val.replace(/"/g, '\\"') + '"]')) {
          var opt = document.createElement('option'); opt.value = val; opt.textContent = pickName; ksel.appendChild(opt);
        }
      } else if (val) {
        var cc = cardById(val);
        pickName = cc ? cc.name : val;
      }
      if (ksel) ksel.value = directOnly ? '' : val;
      if (nmInput) nmInput.value = pickName;
    }
    if (form.id === 'txEntryForm' && txEntry) txEntry.extraTouched = true;
    syncTxFieldLabels(form);
  }

  // ---- 내역 수정 모달 커스텀 계산기 (링크 5) ----
  function txEditCalcInit() {
    var form = byId('txEditForm');
    var inp = form ? form.querySelector('input[name="amount"]') : null;
    var raw = inp ? normalizeCalcExprInput(inp.value) : '';
    txEditCalc = { expr: raw, resultShown: false, confirmed: false };
    updateTxEditCalcUi();
  }
  function updateTxEditCalcUi() {
    var st = txEditCalc;
    var form = byId('txEditForm');
    if (!st || !form) return;
    var inp = form.querySelector('input[name="amount"]');
    var expr = st.expr || '';
    var val = calcEval(expr);
    var hasOp = /[+\-×÷]/.test(expr);
    var pv = byId('txEditPreview');
    if (pv) {
      if (!expr) pv.textContent = '0';
      else if (hasOp && val != null) pv.textContent = displayCalcExpr(expr) + ' = ' + fmtNum(val);
      else pv.textContent = displayCalcExpr(expr);
    }
    if (inp) {
      if (!expr) inp.value = '';
      else inp.value = displayCalcExpr(expr);
    }
  }
  // 계산기 키 입력 공통 처리 — 'invalid'(OK 인데 금액 없음) · 'ok'(OK 확정) · 'handled' · 'ignored'
  function applyCalcKey(st, key) {
    var e = st.expr || '';
    if (key === 'C') { st.expr = ''; st.resultShown = false; st.confirmed = false; }
    else if (key === '⌫') { st.expr = e.slice(0, -1); st.resultShown = false; st.confirmed = false; }
    else if (key === '=') { var v = calcEval(e); if (v != null) { st.expr = calcNumStr(v); st.resultShown = true; } }
    else if (key === 'OK') {
      var vv = calcEval(e);
      if (vv == null || vv <= 0) return 'invalid';
      st.expr = calcNumStr(vv); st.resultShown = true; st.confirmed = true;
      return 'ok';
    } else if (['+', '-', '×', '÷'].indexOf(key) >= 0) {
      if (!e) return 'ignored';
      st.resultShown = false;
      if (/[+\-×÷.]$/.test(e)) e = e.slice(0, -1) + key; else e += key;
      st.expr = e; st.confirmed = false;
    } else if (key === '.') {
      if (st.resultShown) { st.expr = '0.'; st.resultShown = false; }
      else {
        var last = e.split(/[+\-×÷]/).pop();
        if (last.indexOf('.') >= 0) return 'ignored';
        st.expr = e + (!last ? '0.' : '.');
      }
      st.confirmed = false;
    } else if (key === '00') {
      if (st.resultShown) { st.expr = '0'; st.resultShown = false; }
      else if (!e || /[+\-×÷]$/.test(e)) { st.expr = e + '0'; }
      else {
        var last2 = e.split(/[+\-×÷]/).pop();
        if (last2 === '0' || last2.replace(/\D/g, '').length >= 10) return 'ignored';
        st.expr = e + '00';
      }
      st.confirmed = false;
    } else if (/^\d$/.test(key)) {
      if (st.resultShown) { st.expr = key; st.resultShown = false; }
      else {
        var seg = e.split(/[+\-×÷]/).pop();
        if (seg === '0') e = e.slice(0, -1);
        var seg2 = e.split(/[+\-×÷]/).pop();
        if (seg2.replace(/\D/g, '').length >= 10) return 'ignored';
        st.expr = e + key;
      }
      st.confirmed = false;
    } else return 'ignored';
    return 'handled';
  }
  function txEditCalcPress(key) {
    var st = txEditCalc || (txEditCalcInit(), txEditCalc);
    if (!st) return;
    var res = applyCalcKey(st, key);
    if (res === 'invalid') { toast('금액을 입력해 주세요', 'err'); return; }
    if (res === 'ok') {
      updateTxEditCalcUi();
      var kp = byId('txEditKeypad'); if (kp) kp.classList.add('hide');
      toast('금액을 수정했습니다 · 저장을 눌러 주세요', 'ok');
      return;
    }
    if (res === 'handled') updateTxEditCalcUi();
  }
  function openTxEditCalc() {
    var kp = byId('txEditKeypad');
    if (!kp) return;
    txEditCalcInit();
    kp.classList.remove('hide');
    setTimeout(function () { try { kp.scrollIntoView({ block: 'nearest' }); } catch (e) { /* ignore */ } }, 30);
  }

  // ---- 고정 금액 수정/추가 모달 계산기 키패드 ----
  function recCalcInit() {
    var form = byId('recForm');
    var inp = form ? form.querySelector('input[name="amount"]') : null;
    var raw = inp ? normalizeCalcExprInput(inp.value) : '';
    recCalc = { expr: raw, resultShown: false, confirmed: false };
    updateRecCalcUi();
  }
  function updateRecCalcUi() {
    var st = recCalc;
    var form = byId('recForm');
    if (!st || !form) return;
    var inp = form.querySelector('input[name="amount"]');
    var expr = st.expr || '';
    var val = calcEval(expr);
    var hasOp = /[+\-×÷]/.test(expr);
    var pv = byId('recPreview');
    if (pv) {
      if (!expr) pv.textContent = '0';
      else if (hasOp && val != null) pv.textContent = displayCalcExpr(expr) + ' = ' + fmtNum(val);
      else pv.textContent = displayCalcExpr(expr);
    }
    if (inp) inp.value = expr ? displayCalcExpr(expr) : '';
  }
  function recCalcPress(key) {
    var st = recCalc || (recCalcInit(), recCalc);
    if (!st) return;
    var res = applyCalcKey(st, key);
    if (res === 'invalid') { toast('금액을 입력해 주세요', 'err'); return; }
    if (res === 'ok') {
      updateRecCalcUi();
      var kp = byId('recKeypad'); if (kp) kp.classList.add('hide');
      toast('금액을 입력했습니다', 'ok');
      return;
    }
    if (res === 'handled') updateRecCalcUi();
  }
  function openRecCalc() {
    var kp = byId('recKeypad');
    if (!kp) return;
    recCalcInit();
    kp.classList.remove('hide');
    setTimeout(function () { try { kp.scrollIntoView({ block: 'nearest' }); } catch (e) { /* ignore */ } }, 30);
  }

  function openTxnModal(opts) {
    opts = opts || {};
    var t = opts.txnId ? txnById(opts.txnId) : null;
    if (!t) { openTxnEntry(opts); return; }
    closeTxPicker();
    txEditCalc = null;
    var kind = t.kind;
    var date = t.date;
    var bookId = t.bookId;
    var cat = t.categoryId ? catById(t.categoryId) : null;
    var catLbl = cat ? ((PARENT_EMOJI[cat.parent] || '📌') + ' ' + cat.parent + ' · ' + cat.name) : '분류 선택';
    var cardObj = t.cardId ? cardById(t.cardId) : null;
    var cardText = cardObj ? cardObj.name : (t.cardText || '');
    var calcKeysHtml = [['1', '1'], ['2', '2'], ['3', '3'], ['÷', '÷'], ['⌫', '⌫'],
             ['4', '4'], ['5', '5'], ['6', '6'], ['×', '×'], ['C', 'C'],
             ['7', '7'], ['8', '8'], ['9', '9'], ['-', '-'], ['=', '='],
             ['.', '.'], ['0', '0'], ['00', '00'], ['+', '+'], ['OK', 'OK']].map(function (k) {
              return '<button type="button" class="calc-key" data-action="calc-key" data-key="' + esc(k[0]) + '" aria-label="' + esc(k[0] === 'OK' ? '확인' : k[0]) + '">' + esc(k[1]) + '</button>';
            }).join('');
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal tx-modal" id="txEditModal" role="dialog" aria-modal="true">' +
      modalHead('내역 수정') +
      '<div class="tx-pull-hint"><span class="tph-ic">↓</span><span>아래로 당겨서 닫기</span></div>' +
      '<form data-form="tx" data-id="' + (t ? esc(t.id) : '') + '" id="txEditForm" novalidate>' +
        '<div class="seg mb12">' +
          ['expense', 'income', 'transfer'].map(function (k) {
            return '<button type="button" class="seg-btn' + (kind === k ? ' active' : '') + '" data-action="tx-kind" data-kind="' + k + '">' + KIND_LABEL[k] + '</button>';
          }).join('') +
        '</div>' +
        '<input type="hidden" name="kind" value="' + esc(kind) + '">' +
        ((bookId === BOOK_EUNHO || bookId === BOOK_SOI) && kind === 'expense'
          ? '<div class="settle-edit-row"><button type="button" class="settle-check' + (t.settlementStatus === 'settled' ? ' on' : '') + '" data-action="toggle-settle" data-id="' + esc(t.id) + '" role="checkbox" aria-checked="' + (t.settlementStatus === 'settled' ? 'true' : 'false') + '" aria-label="정산 완료"><span class="sc-box" aria-hidden="true">✓</span>정산</button><span class="settle-edit-hint">정산 체크는 즉시 저장되고 상단 미정산·정산 완료 합산에 반영됩니다</span></div>'
          : '') +
        '<input type="hidden" name="date" value="' + esc(date) + '">' +
        '<div class="form-grid two tx-datetime">' +
          '<div class="field dt-field"><label>날짜</label><input type="date" class="input" name="dateInput" value="' + esc(date) + '" required></div>' +
          '<div class="field dt-field"><label>시간 (선택)</label><input type="time" class="input" name="time" value="' + esc(t && t.time ? t.time : '') + '"></div>' +
        '</div>' +
        '<div class="form-grid two tx-datetime mt8">' +
          '<div class="field"><label>금액 (원)</label><input type="text" class="input tx-amount-input" name="amount" inputmode="none" placeholder="0" value="' + esc(t ? fmtNum(t.amount) : '') + '" required autocomplete="off"></div>' +
          '<div class="field"><label>가계부</label><select class="select" name="bookId">' + bookOptionsHtml(bookId) + '</select>' +
            '<div class="tx-quick-books" role="group" aria-label="가계부 바로 이동"><button type="button" class="tx-qb" data-action="tx-quick-book" data-book="' + BOOK_EUNHO + '">은호</button><button type="button" class="tx-qb" data-action="tx-quick-book" data-book="' + BOOK_SOI + '">소이</button></div>' +
          '</div>' +
        '</div>' +
        '<div class="mt8">' +
          '<div class="field field-category"><label class="cat-field-label">' + (kind === 'transfer' ? '저축 분류' : '분류') + '</label>' +
            '<button type="button" class="tx-pick-field" data-action="open-picker" data-picker="category"><span class="tx-pick-label">' + esc(catLbl) + '</span><span class="chev" aria-hidden="true">⌄</span></button>' +
            '<select class="select native-hidden" name="categoryId" aria-hidden="true" tabindex="-1">' + categoryOptionsHtml(t ? t.categoryId : '') + '</select>' +
            '<div class="tx-cat-quick' + (kind === 'transfer' ? '' : ' hide') + '" role="group" aria-label="저축 분류 빠른 선택">' + savingsQuickChipsHtml(t ? t.categoryId : '') + '</div>' +
          '</div>' +
        '</div>' +
        '<div class="form-grid two tx-datetime mt8">' +
          '<div class="field"><label>자산 / 계좌</label><select class="select" name="assetId">' + assetOptionsHtml(t ? t.assetId : '', '자산 없음') + '</select></div>' +
          '<div class="field field-card"><label>카드</label>' +
            '<button type="button" class="tx-pick-field tx-card-pickfield" data-action="open-picker" data-picker="card" aria-label="카드 선택"><span class="tx-pick-label">' + esc(cardText || '카드 선택') + '</span><span class="chev" aria-hidden="true">⌄</span></button>' +
            '<input type="hidden" name="cardName" value="' + esc(cardText) + '">' +
            '<select class="select native-hidden" name="cardId" aria-hidden="true" tabindex="-1">' + cardOptionsHtml(t ? t.cardId : '') + '</select>' +
          '</div>' +
        '</div>' +
        '<div class="mt8"><div class="field field-transfer' + (kind === 'transfer' ? '' : ' hide') + '"><label>저축 도착 계좌 (선택)</label><select class="select" name="toAssetId">' + assetOptionsHtml(t ? t.toAssetId : '', '선택 안 함') + '</select></div></div>' +
        '<div class="form-grid two mt8">' +
          '<div class="field span2"><label>가맹점 / 거래처 (선택)</label><input type="text" class="input" name="merchant" maxlength="80" placeholder="예: 이마트" value="' + esc(t ? t.merchant : '') + '"></div>' +
          '<div class="field span2"><label>태그 (쉼표 구분)</label><input type="text" class="input" name="tags" placeholder="예: 장보기, 육아" value="' + esc(t && t.tags ? t.tags.join(', ') : '') + '"></div>' +
          '<div class="field span2"><label>메모 (선택)</label><input type="text" class="input" name="memo" maxlength="200" value="' + esc(t ? t.memo : '') + '"></div>' +
        '</div>' +
        (t.installmentLabel ? '<div class="small muted mt4">할부: ' + esc(t.installmentLabel) + '</div>' : '') +
        '<div class="entry-keypad tx-edit-keypad hide" id="txEditKeypad">' +
          '<div class="calc-mini"><span class="calc-preview" id="txEditPreview">0</span><span class="small muted">금액 계산기</span></div>' +
          '<div class="calc-grid">' + calcKeysHtml + '</div>' +
        '</div>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot">' +
          '<button type="button" class="btn danger" data-action="tx-delete" data-id="' + esc(t.id) + '" style="margin-right:auto">삭제</button>' +
          '<button type="button" class="btn" data-action="modal-close">취소</button>' +
          '<button type="submit" class="btn primary">수정 저장</button>' +
        '</div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
    var form = byId('modalRoot').querySelector('form[data-form="tx"]');
    if (form) {
      form.setAttribute('data-initial-kind', kind);
      form.setAttribute('data-initial-cat', t ? (t.categoryId || '') : '');
      syncTxnForm(form); syncTxFieldLabels(form);
    }
  }

  // 분류 select 옵션을 현재 종류(지출/수입/저축)에 맞게 숨김·비활성화하고, 저축 빠른 선택 칩·라벨을 맞춘다.
  function applyKindToCategoryField(form, kind) {
    var catSel = form.querySelector('select[name="categoryId"]');
    if (!catSel) return;
    var initialCat = form.getAttribute('data-initial-cat') || '';
    var initialKind = form.getAttribute('data-initial-kind') || '';
    for (var i = 0; i < catSel.options.length; i++) {
      var opt = catSel.options[i];
      var ok = opt.value === '' || opt.getAttribute('data-kind') === kind || opt.getAttribute('data-kind') === 'both';
      opt.hidden = !ok;
      opt.disabled = !ok;
    }
    if (catSel.selectedIndex >= 0 && catSel.options[catSel.selectedIndex].disabled) {
      // 기존 내역의 분류가 아직 지출(kind='expense')인 저축 분류일 때 이전 작업 없이 저장해도 분류가 지워지지 않게 유지
      var keepLegacy = !!(catSel.value && catSel.value === initialCat && kind === initialKind && kind !== 'transfer');
      if (!keepLegacy) catSel.value = '';
    }
    var catField = catSel.parentElement;
    if (catField) {
      var lab = catField.querySelector('.cat-field-label');
      if (lab) lab.textContent = kind === 'transfer' ? '저축 분류' : '분류';
      var quick = catField.querySelector('.tx-cat-quick');
      if (quick) quick.classList.toggle('hide', kind !== 'transfer');
      var qbtns = catField.querySelectorAll('.tx-cat-quick-btn');
      for (var q = 0; q < qbtns.length; q++) qbtns[q].classList.toggle('active', qbtns[q].getAttribute('data-id') === catSel.value);
    }
  }

  function syncTxnForm(form) {
    var kindEl = form.querySelector('input[name="kind"]');
    if (!kindEl) return;
    var kind = kindEl.value;
    var cardField = form.querySelector('.field-card');
    var transferField = form.querySelector('.field-transfer');
    if (cardField) cardField.classList.toggle('hide', kind !== 'expense');
    if (transferField) transferField.classList.toggle('hide', kind !== 'transfer');
    // 저축(kind='transfer')도 분류 칸을 숨기지 않고 상조/청약/적금 분류를 고를 수 있게 그대로 보여 준다.
    applyKindToCategoryField(form, kind);
    syncTxFieldLabels(form);
  }

  function saveTxnForm(form) {
    var fd = new FormData(form);
    var id = form.getAttribute('data-id') || '';
    var kind = String(fd.get('kind') || 'expense');
    var date = String(fd.get('dateInput') || '').trim();
    var amount = parseAmountValue(fd.get('amount'));
    if (!date || !amount || amount <= 0) { showFormError(form, '날짜와 0보다 큰 금액을 입력해 주세요.'); return; }
    var bookId = String(fd.get('bookId') || '');
    if (!bookId || isAllBooks(bookId) || !store.books.some(function (b) { return b.id === bookId; })) bookId = BOOK_SOEUN;
    var categoryId = String(fd.get('categoryId') || '') || null;
    var assetId = String(fd.get('assetId') || '') || null;
    var cardId = String(fd.get('cardId') || '') || null;
    var cardNameTxt = String(fd.get('cardName') || '').trim();
    var toAssetId = String(fd.get('toAssetId') || '') || null;
    // 저축은 도착 계좌가 선택 사항이다. 출금·도착 계좌를 둘 다 골랐고 같을 때만 막는다.
    if (kind === 'transfer' && assetId && toAssetId && assetId === toAssetId) { showFormError(form, '출금 계좌와 도착 계좌가 같습니다.'); return; }
    if (kind !== 'expense') { cardId = null; cardNameTxt = ''; }
    if (kind !== 'transfer') toAssetId = null;
    // 분류는 현재 종류에 맞는 것만 저장한다(저축 → 저축 분류만, 지출/수입 → 저축 분류 제외).
    if (categoryId) {
      var catPick = catById(categoryId);
      if (kind === 'transfer') { if (!isSavingsCategory(catPick)) categoryId = null; }
      else if (catPick && catPick.kind === 'transfer') categoryId = null;
    }
    // 카드: 목록 선택(newcard:이름) · 직접 입력 이름을 실제 ledger_cards 행과 연결
    var cardText = null;
    if (kind === 'expense') {
      if (cardId && cardId.indexOf('newcard:') === 0) {
        var newName = cardId.slice(8);
        var foundNew = findCardByName(newName);
        if (foundNew) cardId = foundNew.id;
        else {
          var nc = { id: uid('cd'), name: newName, issuer: '기타', type: 'credit', last4: null, defaultBookId: null, monthlyTarget: 0, perfStartDay: 1, paymentDay: null, instant: false, settlementAssetId: null, settlementDay: null, color: '#475569', memo: '', sortOrder: store.cards.length + 1, active: true };
          store.cards.push(nc);
          cardId = nc.id;
        }
      }
      if (!cardId && cardNameTxt) {
        var matched = findCardByName(cardNameTxt);
        if (matched) cardId = matched.id;
        else cardText = cardNameTxt;
      }
    }
    var card = cardId ? cardById(cardId) : null;
    var existing = id ? txnById(id) : null;
    var instant = false, status = 'none', settledDate = null;
    if (kind === 'expense' && card && card.instant) {
      instant = true;
      if (existing && existing.instant) { status = existing.settlementStatus; settledDate = existing.settledDate; }
      else status = 'unsettled';
    }
    // 은호·소이 가계부에서 정산 체크를 이미 켜 둔 거래는 저장 시에도 상태 유지
    if (kind === 'expense' && existing && (bookId === BOOK_EUNHO || bookId === BOOK_SOI) && existing.instant && existing.settlementStatus !== 'none') {
      instant = true; status = existing.settlementStatus; settledDate = existing.settledDate;
    }
    var instField = form.querySelector('[name="installmentLabel"]');
    var installmentLabel = instField ? (String(fd.get('installmentLabel') || '').trim() || null) : undefined;
    var t = {
      bookId: bookId, date: date, time: String(fd.get('time') || '') || null, kind: kind, amount: amount,
      categoryId: categoryId, assetId: assetId, toAssetId: toAssetId, cardId: cardId,
      merchant: String(fd.get('merchant') || '').trim(), memo: String(fd.get('memo') || '').trim(), tags: splitTags(fd.get('tags')),
      instant: instant, settlementStatus: status, settledDate: settledDate
    };
    if (installmentLabel !== undefined) t.installmentLabel = installmentLabel;
    var txIdForKey = existing ? existing.id : uid('tx');
    // 직접입력 카드명은 settings.extra.cardText 에도 보관(DB 스키마 무변경)
    var ctMap = cardTextMap();
    if (cardText) { t.cardText = cardText; ctMap[txIdForKey] = cardText; }
    else { delete t.cardText; if (ctMap[txIdForKey]) delete ctMap[txIdForKey]; }
    saveSettingsExtra();
    if (existing) {
      Object.assign(existing, t);
    } else {
      t.id = txIdForKey;
      t.recurringRuleId = null;
      t.source = 'manual';
      t.ingestHash = null;
      t.rawSms = null;
      t.importBatchId = null;
      t.createdAt = new Date().toISOString();
      t.createdBy = notifLocalActor();
      store.transactions.push(t);
    }
    persist();
    closeModal();
    renderApp();
    toast(existing ? '내역을 수정했습니다' : '내역을 추가했습니다', 'ok');
    if (ui.catDrill && !form.getAttribute('data-entry')) reopenCatDrillIfAny();
    else if (ui.settleDrill && !form.getAttribute('data-entry')) reopenSettleDrillIfAny();
  }

  // ===========================================================================
  // 18-B. 모바일 풀스크린 신규 내역 입력 (+ 버튼) — 커스텀 계산기 키패드 · 즐겨 찾는 태그
  // ===========================================================================
  function entryFavItems(kind) {
    var useCount = {};
    store.transactions.forEach(function (t) {
      if (!bookTxnMatch(t, ui.bookId) || t.kind !== kind || !t.categoryId) return;
      useCount[t.categoryId] = (useCount[t.categoryId] || 0) + 1;
    });
    var cats = store.categories.filter(function (c) { return c.active !== false && c.kind === kind && c.name; })
      .sort(function (a, b) { return (useCount[b.id] || 0) - (useCount[a.id] || 0) || (a.sortOrder || 0) - (b.sortOrder || 0); })
      .slice(0, 5)
      .map(function (c) {
        return { type: 'cat', id: c.id, label: (PARENT_EMOJI[c.parent] || '📌') + ' ' + c.name, color: PALETTE[(c.sortOrder || 0) % PALETTE.length] };
      });
    var tagCount = {}, tagRecent = [];
    store.transactions.slice().sort(function (a, b) {
      if (a.date !== b.date) return a.date < b.date ? 1 : -1;
      return (b.createdAt || '') < (a.createdAt || '') ? -1 : 1;
    }).forEach(function (t) {
      if (!bookTxnMatch(t, ui.bookId)) return;
      (t.tags || []).forEach(function (tg) {
        if (!tagCount[tg]) tagRecent.push(tg);
        tagCount[tg] = (tagCount[tg] || 0) + 1;
      });
    });
    var meta = tagMeta();
    var favOrder = Object.keys(meta).filter(function (tg) { return meta[tg] && meta[tg].favorite; })
      .sort(function (a, b) {
        var oa = meta[a] && meta[a].order != null ? Number(meta[a].order) : 9999;
        var ob = meta[b] && meta[b].order != null ? Number(meta[b].order) : 9999;
        if (oa !== ob) return oa - ob;
        return (tagCount[b] || 0) - (tagCount[a] || 0) || a.localeCompare(b);
      });
    var recentSorted = tagRecent.slice().sort(function (a, b) { return tagCount[b] - tagCount[a]; });
    var picked = [];
    favOrder.forEach(function (tg) { if (picked.indexOf(tg) < 0 && picked.length < 4) picked.push(tg); });
    recentSorted.forEach(function (tg) { if (picked.indexOf(tg) < 0 && picked.length < 4) picked.push(tg); });
    var tags = picked.map(function (tg) { return { type: 'tag', tag: tg, color: tagColor(tg), fav: !!(meta[tg] && meta[tg].favorite) }; });
    return cats.concat(tags);
  }

  function entryFavHtml(kind) {
    var items = entryFavItems(kind);
    if (!items.length) return '<div class="fav-empty">자주 쓰는 분류·태그가 아직 없어요.</div>';
    var h = '<div class="fav-title">즐겨 찾는 태그</div><div class="fav-grid">';
    items.forEach(function (it) {
      if (it.type === 'cat') {
        h += '<button type="button" class="fav-chip" data-action="fav-cat" data-id="' + esc(it.id) + '"><span class="fav-kind">분류</span><span class="fav-name" style="border-color:' + it.color + ';color:' + it.color + '">' + esc(it.label) + '</span></button>';
      } else {
        h += '<button type="button" class="fav-chip" data-action="fav-tag" data-tag="' + esc(it.tag) + '"><span class="fav-kind">태그</span><span class="fav-name" style="border-color:' + it.color + ';color:' + it.color + '">#' + esc(it.tag) + '</span></button>';
      }
    });
    return h + '</div>';
  }

  function entryInstPopHtml() {
    var st = txEntry || { installmentMonths: 0 };
    var h = '<button type="button" class="chip' + (!st.installmentMonths ? ' active' : '') + '" data-action="entry-inst" data-months="0">일시불</button>';
    for (var m = 2; m <= 12; m++) {
      h += '<button type="button" class="chip' + (st.installmentMonths === m ? ' active' : '') + '" data-action="entry-inst" data-months="' + m + '">' + m + '개월</button>';
    }
    return h;
  }

  function txEntryHtml(opts) {
    opts = opts || {};
    var st = txEntry;
    var kind = st.kind || 'expense';
    var bookId = resolveRealBookId(opts.bookId || ui.bookId);
    var date = st.date;
    var h = '<div class="modal-backdrop entry-backdrop" data-action="modal-close"><div class="modal entry-modal" id="txEntry" role="dialog" aria-modal="true">' +
      '<form data-form="tx" id="txEntryForm" data-entry="1" novalidate>' +
        '<input type="hidden" name="kind" value="' + esc(kind) + '">' +
        '<input type="hidden" name="dateInput" value="' + esc(date) + '">' +
        '<input type="hidden" name="amount" value="">' +
        '<input type="hidden" name="installmentLabel" value="">' +
        '<div class="entry-head">' +
          '<div class="entry-date-nav">' +
            '<button type="button" class="entry-hbtn" data-action="entry-date-prev" aria-label="이전 날짜">‹</button>' +
            '<span class="entry-date-lbl" id="entryDateLbl">' + esc(date.replace(/-/g, '/')) + '</span>' +
            '<button type="button" class="entry-hbtn" data-action="entry-date-next" aria-label="다음 날짜">›</button>' +
          '</div>' +
          '<div class="entry-kind-wrap">' +
            '<button type="button" class="entry-kind-btn" data-action="entry-kind-menu" aria-label="내역 종류 선택"><span id="entryKindLbl">' + esc(KIND_LABEL[kind] || '지출') + '</span> ⌄ 추가</button>' +
            '<div class="entry-kind-menu hide" id="entryKindMenu">' +
              ['expense', 'income', 'transfer'].map(function (k) {
                return '<button type="button" class="' + (k === kind ? 'active' : '') + '" data-action="entry-kind" data-kind="' + k + '">' + KIND_LABEL[k] + '</button>';
              }).join('') +
            '</div>' +
          '</div>' +
          '<button type="button" class="entry-close" data-action="modal-close" aria-label="닫기">✕</button>' +
        '</div>' +
        '<div class="entry-amount-row">' +
          '<button type="button" class="entry-amount-display" data-action="calc-show" aria-label="금액 입력">' +
            '<span class="entry-won">₩</span>' +
            '<span class="entry-amount-text placeholder" id="entryAmountText">금액을 입력하세요</span>' +
            '<span class="entry-caret" aria-hidden="true"></span>' +
          '</button>' +
          '<input type="text" class="entry-amount-native hide" name="amountNative" inputmode="numeric" enterkeyhint="done" autocomplete="off" placeholder="금액" aria-label="금액 직접 입력">' +
          '<div class="entry-amount-side">' +
            '<span class="entry-currency">KRW</span>' +
            '<button type="button" class="entry-inst-btn' + (kind === 'expense' ? '' : ' hide') + '" id="entryInstBtn" data-action="entry-inst-toggle">할부</button>' +
          '</div>' +
        '</div>' +
        '<div class="entry-inst-pop hide" id="entryInstPop"></div>' +
        '<div class="entry-body" id="entryBody">' +
          '<div class="entry-fav' + (kind === 'expense' ? '' : ' hide') + '" id="entryFavBox">' + (kind === 'expense' ? entryFavHtml(kind) : '') + '</div>' +
          '<div class="entry-row">' +
            '<label class="entry-lbl">내용</label>' +
            '<input type="text" class="entry-input" name="merchant" maxlength="80" placeholder="내용을 입력하세요" autocomplete="off">' +
          '</div>' +
          '<div class="entry-row">' +
            '<label class="entry-lbl">태그</label>' +
            '<button type="button" class="entry-tag-quick" data-action="entry-tag-focus">⚡ 태그 바로가기</button>' +
            '<input type="text" class="entry-input" name="tags" placeholder="태그 입력" autocomplete="off">' +
          '</div>' +
          '<div class="entry-more">' +
            '<div class="field entry-field-category"><label class="cat-field-label">' + (kind === 'transfer' ? '저축 분류' : '분류') + '</label>' +
              '<button type="button" class="tx-pick-field" data-action="open-picker" data-picker="category"><span class="tx-pick-label">분류 선택</span><span class="chev" aria-hidden="true">⌄</span></button>' +
              '<select class="select native-hidden" name="categoryId" aria-hidden="true" tabindex="-1">' + categoryOptionsHtml('') + '</select>' +
              '<div class="tx-cat-quick' + (kind === 'transfer' ? '' : ' hide') + '" role="group" aria-label="저축 분류 빠른 선택">' + savingsQuickChipsHtml('') + '</div></div>' +
            '<div class="entry-two">' +
              '<div class="field"><label>가계부</label><select class="select" name="bookId">' + bookOptionsHtml(bookId) + '</select></div>' +
              '<div class="field dt-field"><label>시간 (선택)</label><input type="time" class="input" name="time" value=""></div>' +
            '</div>' +
            '<div class="entry-two">' +
              '<div class="field"><label>자산 / 계좌</label><select class="select" name="assetId">' + assetOptionsHtml('', '자산 없음') + '</select></div>' +
              '<div class="field entry-field-card"><label>카드</label>' +
                '<button type="button" class="tx-pick-field tx-card-pickfield" data-action="open-picker" data-picker="card" aria-label="카드 선택"><span class="tx-pick-label">카드 선택</span><span class="chev" aria-hidden="true">⌄</span></button>' +
                '<input type="hidden" name="cardName" value="">' +
                '<select class="select native-hidden" name="cardId" aria-hidden="true" tabindex="-1">' + cardOptionsHtml('') + '</select></div>' +
            '</div>' +
            '<div class="field entry-field-transfer' + (kind === 'transfer' ? '' : ' hide') + '"><label>저축 도착 계좌 (선택)</label><select class="select" name="toAssetId">' + assetOptionsHtml('', '선택 안 함') + '</select></div>' +
            '<div class="field"><label>메모 (선택)</label><input type="text" class="input entry-input" name="memo" maxlength="200" placeholder="메모를 입력하세요"></div>' +
          '</div>' +
          '<div class="form-error alert err hide"></div>' +
        '</div>' +
        '<div class="entry-savebar">' +
          '<button type="submit" class="entry-save" id="entrySaveBtn">저장</button>' +
        '</div>' +
        '<div class="entry-keypad" id="entryKeypad">' +
          '<div class="calc-mini">' +
            '<span class="calc-preview" id="entryPreview">0</span>' +
            '<button type="button" class="calc-mode-btn" id="entryKbToggle" data-action="calc-toggle-os">키보드 전환</button>' +
          '</div>' +
          '<div class="calc-grid">' +
            [['1', '1'], ['2', '2'], ['3', '3'], ['÷', '÷'], ['⌫', '⌫'],
             ['4', '4'], ['5', '5'], ['6', '6'], ['×', '×'], ['C', 'C'],
             ['7', '7'], ['8', '8'], ['9', '9'], ['-', '-'], ['=', '='],
             ['.', '.'], ['0', '0'], ['00', '00'], ['+', '+'], ['OK', 'OK']].map(function (k) {
              return '<button type="button" class="calc-key" data-action="calc-key" data-key="' + esc(k[0]) + '" aria-label="' + esc(k[0] === 'OK' ? '확인' : k[0]) + '">' + esc(k[1]) + '</button>';
            }).join('') +
          '</div>' +
        '</div>' +
      '</form>' +
    '</div></div>';
    return h;
  }

  function openTxnEntry(opts) {
    opts = Object.assign({}, opts || {});
    // 통합(__all__) 상태에서 + 를 눌러도 실제 저장 가계부는 공용(BOOK_SOEUN) 기본값
    opts.bookId = resolveRealBookId(opts.bookId || ui.bookId);
    closeTxPicker();
    txEntry = {
      kind: opts.kind || 'expense', date: opts.date || ui.selectedDate || todayYMD(),
      expr: '', resultShown: false, osKeyboard: false, installmentMonths: 0,
      extraTouched: false, amountConfirmed: false, kindMenu: false, instOpen: false
    };
    openModal(txEntryHtml(opts));
    var form = byId('txEntryForm');
    if (form) {
      updateEntryKindUi(form);
      updateEntryCalcUi();
      syncTxFieldLabels(form);
    }
  }

  function displayCalcExpr(expr) {
    if (!expr) return '';
    var tokens = String(expr).match(/\d+(?:\.\d*)?|[+\-×÷]/g) || [];
    var out = '';
    tokens.forEach(function (tk) {
      if (/^[+\-×÷]$/.test(tk)) { out += ' ' + tk + ' '; return; }
      var parts = tk.split('.');
      out += Number(parts[0] || 0).toLocaleString('ko-KR') + (parts.length > 1 ? '.' + parts[1] : '');
    });
    return out;
  }

  function normalizeCalcExprInput(raw) {
    return String(raw == null ? '' : raw).replace(/,/g, '').replace(/\s+/g, '').replace(/\*/g, '×').replace(/\//g, '÷').replace(/[^\d.+×÷\-]/g, '');
  }
  function parseAmountValue(raw) {
    var s = normalizeCalcExprInput(raw);
    if (!s) return 0;
    var v = calcEval(s);
    if (v != null) return Math.round(v);
    return Math.round(Number(s.replace(/[^\d.\-]/g, '')) || 0);
  }
  function calcEval(expr) {
    var s = String(expr == null ? '' : expr).replace(/\s+/g, '');
    while (s && /[+\-×÷.]$/.test(s)) s = s.slice(0, -1);
    if (!s) return null;
    var tokens = s.match(/\d+(?:\.\d+)?|[+\-×÷]/g);
    if (!tokens || tokens.join('') !== s) return null;
    for (var i = 0; i < tokens.length; i++) {
      var isOp = /^[+\-×÷]$/.test(tokens[i]);
      if ((i % 2 === 0) === isOp) return null;
    }
    var terms = [parseFloat(tokens[0])];
    var addOps = [];
    for (var j = 1; j < tokens.length; j += 2) {
      var op = tokens[j];
      var val = parseFloat(tokens[j + 1]);
      if (!isFinite(val)) return null;
      if (op === '×' || op === '÷') {
        if (op === '÷' && val === 0) return null;
        terms[terms.length - 1] = op === '×' ? terms[terms.length - 1] * val : terms[terms.length - 1] / val;
      } else {
        addOps.push(op);
        terms.push(val);
      }
    }
    var res = terms[0];
    for (var k = 0; k < addOps.length; k++) res = addOps[k] === '+' ? res + terms[k + 1] : res - terms[k + 1];
    if (!isFinite(res)) return null;
    return Math.round(res * 100) / 100;
  }

  function calcNumStr(v) {
    var r = Math.round(Number(v) * 100) / 100;
    return String(r);
  }

  function updateEntryCalcUi() {
    var st = txEntry;
    var modal = byId('txEntry');
    if (!st || !modal) return;
    var expr = st.expr || '';
    var val = calcEval(expr);
    var hasOp = /[+\-×÷]/.test(expr);
    var amountText = byId('entryAmountText');
    if (amountText) {
      if (!expr) { amountText.textContent = '금액을 입력하세요'; amountText.classList.add('placeholder'); }
      else { amountText.textContent = displayCalcExpr(expr); amountText.classList.remove('placeholder'); }
    }
    var preview = byId('entryPreview');
    if (preview) {
      if (!expr) preview.textContent = '0';
      else if (hasOp && val != null) preview.textContent = displayCalcExpr(expr) + ' = ' + fmtNum(val);
      else preview.textContent = displayCalcExpr(expr);
    }
    var form = byId('txEntryForm');
    var hidden = form ? form.querySelector('input[name="amount"]') : null;
    if (hidden) hidden.value = (val != null && val > 0) ? calcNumStr(val) : '';
    var btn = byId('entrySaveBtn');
    if (btn) {
      var ok = val != null && val > 0;
      btn.classList.toggle('ready', ok);
      btn.classList.toggle('emphasis', !!(st.amountConfirmed && ok));
      btn.textContent = ok ? ('저장 · ₩ ' + fmtNum(Math.round(val))) : '저장';
    }
    modal.classList.toggle('os-kb', !!st.osKeyboard);
    var display = modal.querySelector('.entry-amount-display');
    var native = modal.querySelector('.entry-amount-native');
    if (display) display.classList.toggle('hide', !!st.osKeyboard);
    if (native) {
      native.classList.toggle('hide', !st.osKeyboard);
      if (st.osKeyboard) native.value = displayCalcExpr(expr);
    }
    var kbBtn = byId('entryKbToggle');
    if (kbBtn) kbBtn.textContent = st.osKeyboard ? '키배열' : '키보드 전환';
  }

  function calcPress(key) {
    var st = txEntry;
    if (!st) return;
    var e = st.expr || '';
    if (key === 'C') {
      st.expr = ''; st.resultShown = false; st.amountConfirmed = false;
    } else if (key === '⌫') {
      st.expr = e.slice(0, -1); st.resultShown = false; st.amountConfirmed = false;
    } else if (key === '=') {
      var v = calcEval(e);
      if (v != null) { st.expr = calcNumStr(v); st.resultShown = true; }
    } else if (key === 'OK') {
      calcConfirm();
      return;
    } else if (['+', '-', '×', '÷'].indexOf(key) >= 0) {
      if (!e) return;
      st.resultShown = false;
      if (/[+\-×÷.]$/.test(e)) e = e.slice(0, -1) + key;
      else e += key;
      st.expr = e;
      st.amountConfirmed = false;
    } else if (key === '.') {
      if (st.resultShown) { st.expr = '0.'; st.resultShown = false; }
      else {
        var last = e.split(/[+\-×÷]/).pop();
        if (last.indexOf('.') >= 0) return;
        st.expr = e + (!last ? '0.' : '.');
      }
      st.amountConfirmed = false;
    } else if (key === '00') {
      if (st.resultShown) { st.expr = '0'; st.resultShown = false; }
      else if (!e || /[+\-×÷]$/.test(e)) { st.expr = e + '0'; }
      else {
        var last2 = e.split(/[+\-×÷]/).pop();
        if (last2 === '0' || last2.replace(/\D/g, '').length >= 10) return;
        st.expr = e + '00';
      }
      st.amountConfirmed = false;
    } else if (/^\d$/.test(key)) {
      if (st.resultShown) { st.expr = key; st.resultShown = false; }
      else {
        var seg = e.split(/[+\-×÷]/).pop();
        if (seg === '0') e = e.slice(0, -1);
        var seg2 = e.split(/[+\-×÷]/).pop();
        if (seg2.replace(/\D/g, '').length >= 10) return;
        st.expr = e + key;
      }
      st.amountConfirmed = false;
    } else {
      return;
    }
    var form = byId('txEntryForm');
    if (form && txEntry) {
      var err = form.querySelector('.form-error'); if (err) err.classList.add('hide');
    }
    updateEntryCalcUi();
  }

  function calcConfirm() {
    var st = txEntry;
    if (!st) return;
    var v = calcEval(st.expr);
    if (v == null || v <= 0) { toast('금액을 입력해 주세요', 'err'); return; }
    st.expr = calcNumStr(v);
    st.resultShown = true;
    st.amountConfirmed = true;
    updateEntryCalcUi();
    var form = byId('txEntryForm');
    if (!form) return;
    if (!st.extraTouched) {
      saveTxnForm(form);
    } else {
      var btn = byId('entrySaveBtn');
      if (btn) btn.classList.add('emphasis');
      toast('금액을 확정했습니다 · 저장을 눌러 주세요', 'ok');
    }
  }

  function updateFavActive(form) {
    var fav = byId('entryFavBox');
    if (!fav || !form) return;
    var catSel = form.querySelector('select[name="categoryId"]');
    var tagInput = form.querySelector('input[name="tags"]');
    var catId = catSel ? catSel.value : '';
    var tags = splitTags(tagInput ? tagInput.value : '');
    var chips = fav.querySelectorAll('.fav-chip');
    for (var i = 0; i < chips.length; i++) {
      var ch = chips[i];
      var act = ch.getAttribute('data-action') === 'fav-cat' ? (ch.getAttribute('data-id') === catId) : (tags.indexOf(ch.getAttribute('data-tag')) >= 0);
      ch.classList.toggle('active', act);
    }
  }

  function updateEntryKindUi(form) {
    var st = txEntry;
    if (!st || !form) return;
    var kind = st.kind || 'expense';
    var kindEl = form.querySelector('input[name="kind"]');
    if (kindEl) kindEl.value = kind;
    var lbl = byId('entryKindLbl');
    if (lbl) lbl.textContent = KIND_LABEL[kind] || kind;
    var catField = form.querySelector('.entry-field-category');
    // 저축도 분류 칸을 숨기지 않는다 — 저축 선택 시 저축 대분류(상조·청약·적금)만 보이고 빠른 선택 칩을 보여 준다.
    if (catField) { catField.classList.remove('hide'); }
    var cardField = form.querySelector('.entry-field-card');
    if (cardField) cardField.classList.toggle('hide', kind !== 'expense');
    var transferField = form.querySelector('.entry-field-transfer');
    if (transferField) transferField.classList.toggle('hide', kind !== 'transfer');
    var instBtn = byId('entryInstBtn');
    if (instBtn) instBtn.classList.toggle('hide', kind !== 'expense');
    var instPop = byId('entryInstPop');
    if (kind !== 'expense' && instPop) { instPop.classList.add('hide'); st.instOpen = false; }
    if (kind !== 'expense' && st.installmentMonths) {
      st.installmentMonths = 0;
      var il = form.querySelector('input[name="installmentLabel"]');
      if (il) il.value = '';
    }
    if (instBtn) instBtn.textContent = st.installmentMonths ? ('할부 ' + st.installmentMonths + '개월') : '할부';
    var fav = byId('entryFavBox');
    if (fav) {
      fav.classList.toggle('hide', kind !== 'expense');
      if (kind === 'expense') fav.innerHTML = entryFavHtml(kind);
    }
    applyKindToCategoryField(form, kind);
    var menu = byId('entryKindMenu');
    if (menu) {
      menu.classList.add('hide');
      var bs = menu.querySelectorAll('button');
      for (var j = 0; j < bs.length; j++) bs[j].classList.toggle('active', bs[j].getAttribute('data-kind') === kind);
    }
    st.kindMenu = false;
    syncTxFieldLabels(form);
    updateFavActive(form);
  }

  function setEntryKind(kind) {
    if (!txEntry) return;
    if (['expense', 'income', 'transfer'].indexOf(kind) < 0) kind = 'expense';
    txEntry.kind = kind;
    var form = byId('txEntryForm');
    if (!form) return;
    updateEntryKindUi(form);
    updateEntryCalcUi();
  }

  function setEntryDate(ds) {
    if (!txEntry) return;
    txEntry.date = ds;
    var form = byId('txEntryForm');
    if (form) {
      var di = form.querySelector('input[name="dateInput"]');
      if (di) di.value = ds;
    }
    var lbl = byId('entryDateLbl');
    if (lbl) lbl.textContent = ds.replace(/-/g, '/');
  }

  function openTodoSheet() {
    var todos = store.todos.slice().sort(function (a, b) {
      if (a.done !== b.done) return a.done ? 1 : -1;
      return (a.dueDate || '9999') < (b.dueDate || '9999') ? -1 : 1;
    });
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" id="todoSheet" role="dialog" aria-modal="true">' +
      modalHead('TODO · 할 일') +
      '<div class="between mb8"><span class="note">미완료 ' + todos.filter(function (t) { return !t.done; }).length + '건</span>' +
      '<button type="button" class="btn sm primary" data-action="todo-add">＋ 할 일 추가</button></div>';
    if (!todos.length) h += '<div class="empty">할 일이 없어요.</div>';
    else {
      h += '<div class="master-list">';
      todos.forEach(function (td) {
        h += '<div class="settings-row"><div class="sr-main"><div class="sr-title" style="' + (td.done ? 'text-decoration:line-through;color:var(--muted)' : '') + '">' + (td.priority === 1 ? '🔴 ' : td.priority === 3 ? '⚪ ' : '') + esc(td.title) + '</div>' +
          '<div class="sr-sub">' + (td.dueDate ? '마감 ' + esc(td.dueDate) : '마감 없음') + (td.bookId ? ' · ' + esc(bookName(td.bookId)) : '') + '</div></div>' +
          '<div class="sr-actions"><button type="button" class="icon-btn" data-action="todo-toggle" data-id="' + esc(td.id) + '" title="완료 토글">' + (td.done ? '↩️' : '✅') + '</button>' +
          '<button type="button" class="icon-btn" data-action="todo-edit" data-id="' + esc(td.id) + '" title="수정">✏️</button>' +
          '<button type="button" class="icon-btn" data-action="todo-delete" data-id="' + esc(td.id) + '" title="삭제">🗑️</button></div></div>';
      });
      h += '</div>';
    }
    h += '</div></div>';
    openModal(h);
  }

  // ---- 공유 메모: 전체 화면 목록 · 보기/편집기 ----
  function memoStamp(m) {
    return (m && (m.updatedAt || m.createdAt)) || '';
  }
  function fmtMemoDate(iso) {
    if (!iso) return '';
    var d = new Date(iso);
    if (isNaN(d.getTime())) return '';
    function p2(n) { return n < 10 ? '0' + n : String(n); }
    return d.getFullYear() + '년 ' + p2(d.getMonth() + 1) + '월 ' + p2(d.getDate()) + '일 ' + p2(d.getHours()) + ':' + p2(d.getMinutes()) + ':' + p2(d.getSeconds());
  }
  function sortedMemos() {
    var dir = ui.memoSort === 'asc' ? 1 : -1;
    return store.memos.slice().sort(function (a, b) {
      var ta = memoStamp(a), tb = memoStamp(b);
      if (ta < tb) return -1 * dir;
      if (ta > tb) return 1 * dir;
      return String(a.id || '') < String(b.id || '') ? -1 : 1;
    });
  }
  function openMemoSheet() {
    var memos = sortedMemos();
    var asc = ui.memoSort === 'asc';
    var sortLabel = asc ? '수정일 오름차순' : '수정일 내림차순';
    var h = '<div class="modal-backdrop memo-backdrop" data-action="modal-close">' +
      '<div class="modal memo-modal memo-list" id="memoSheet" role="dialog" aria-modal="true" aria-label="공유 메모">' +
        '<div class="memo-head">' +
          '<button type="button" class="modal-close memo-back-btn" data-action="modal-close" aria-label="뒤로">←</button>' +
          '<h2 class="memo-head-title">공유 메모</h2>' +
          '<button type="button" class="memo-sort-btn" data-action="memo-sort" aria-label="정렬 변경: ' + sortLabel + '"><span class="memo-sort-ic" aria-hidden="true">≡</span><span>' + sortLabel + '</span></button>' +
        '</div>' +
        '<div class="memo-list-body">';
    if (!memos.length) {
      h += '<div class="memo-empty"><span class="big">📝</span>아직 메모가 없어요<br><span class="muted small">아래 ‘메모 추가하기’로 첫 메모를 남겨 보세요.</span></div>';
    } else {
      memos.forEach(function (m) {
        h += '<button type="button" class="memo-row" data-action="memo-open" data-id="' + esc(m.id) + '">' +
          '<span class="memo-row-main">' +
            '<span class="memo-row-title">' + (m.pinned ? '📌 ' : '') + esc(m.title || '(제목 없음)') + '</span>' +
            '<span class="memo-row-date">' + esc(fmtMemoDate(memoStamp(m))) + '</span>' +
          '</span>' +
          '<span class="memo-row-chev" aria-hidden="true">›</span>' +
        '</button>';
      });
    }
    h += '</div>' +
      '<div class="memo-foot"><button type="button" class="btn primary memo-add-btn" data-action="memo-add">메모 추가하기</button></div>' +
    '</div></div>';
    openModal(h);
  }

  function memoFormSnapshot(form) {
    var f = new FormData(form);
    return {
      title: String(f.get('title') || '').trim(),
      body: String(f.get('body') || ''),
      pinned: !!f.get('pinned'),
      bookId: String(f.get('bookId') || ''),
      tags: splitTags(f.get('tags')).join(', ')
    };
  }
  function memoIsDirty(form) {
    if (!memoEditorState || !form) return false;
    var cur = memoFormSnapshot(form), init = memoEditorState.initial;
    if (cur.title !== String(init.title || '').trim()) return true;
    if (cur.body !== String(init.body || '')) return true;
    if (cur.pinned !== !!init.pinned) return true;
    if (cur.bookId !== String(init.bookId || '')) return true;
    if (cur.tags !== splitTags(init.tags).join(', ')) return true;
    return false;
  }
  function showMemoConfirm(mode) {
    var box = byId('memoConfirm');
    if (!box) return;
    memoConfirmMode = mode;
    var titleEl = byId('memoConfirmTitle'), msgEl = byId('memoConfirmMsg'), yesEl = byId('memoConfirmYes');
    if (mode === 'delete') {
      titleEl.textContent = '메모를 삭제할까요?';
      msgEl.textContent = '삭제한 메모는 되돌릴 수 없어요.';
      yesEl.textContent = '삭제';
    } else {
      titleEl.textContent = '저장하지 않은 변경사항이 있어요';
      msgEl.textContent = '닫으면 변경한 내용이 사라져요.';
      yesEl.textContent = '닫기';
    }
    box.classList.remove('hide');
  }
  function hideMemoConfirm() {
    memoConfirmMode = null;
    var box = byId('memoConfirm');
    if (box) box.classList.add('hide');
  }
  function exitMemoEditor() {
    var origin = memoEditorState ? memoEditorState.origin : 'app';
    memoEditorState = null;
    memoConfirmMode = null;
    if (origin === 'list') openMemoSheet();
    else { closeModal(); renderApp(); }
  }
  function closeMemoEditor(force) {
    var form = document.querySelector('#memoEditor form[data-form="memo"]');
    if (!force && form && memoIsDirty(form)) { showMemoConfirm('discard'); return; }
    exitMemoEditor();
  }
  function confirmMemoDialog() {
    var mode = memoConfirmMode;
    if (!mode) return;
    if (mode === 'delete') {
      var id = memoEditorState ? memoEditorState.id : '';
      var m = id ? store.memos.filter(function (x) { return x.id === id; })[0] : null;
      hideMemoConfirm();
      if (m) {
        store.memos = store.memos.filter(function (x) { return x.id !== id; });
        persist();
        renderApp();
        toast('메모를 삭제했습니다', 'ok');
      }
      exitMemoEditor();
      return;
    }
    exitMemoEditor();
  }

  function openTodoModal(id) {
    var td = id ? store.todos.filter(function (x) { return x.id === id; })[0] : null;
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
        modalHead(td ? '할 일 수정' : 'TODO 추가') +
        '<form data-form="todo" data-id="' + (td ? esc(td.id) : '') + '">' +
          '<div class="stack">' +
            '<div class="field"><label>할 일</label><input class="input" name="title" maxlength="120" required value="' + esc(td ? td.title : '') + '" placeholder="예: 아기 예방접종 예약"></div>' +
            '<div class="form-grid two">' +
              '<div class="field"><label>마감일 (선택)</label><input type="date" class="input" name="dueDate" value="' + esc(td && td.dueDate ? td.dueDate : '') + '"></div>' +
              '<div class="field"><label>우선순위</label><select class="select" name="priority">' + optionsHtml([[1, '높음 🔴'], [2, '보통'], [3, '낮음 ⚪']], td ? td.priority : 2) + '</select></div>' +
              '<div class="field"><label>가계부</label><select class="select" name="bookId">' + optionsHtml(store.books.map(function (b) { return [b.id, displayBookName(b)]; }), td ? td.bookId : resolveRealBookId(ui.bookId), '가계부 없음') + '</select></div>' +
              '<div class="field"><label>태그 (쉼표)</label><input class="input" name="tags" value="' + esc(td && td.tags ? td.tags.join(', ') : '') + '"></div>' +
            '</div>' +
            '<div class="field"><label>메모 (선택)</label><input class="input" name="memo" maxlength="200" value="' + esc(td ? td.memo : '') + '"></div>' +
          '</div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
        '</form>' +
      '</div></div>'
    );
  }

  function openMemoModal(id, opts) {
    opts = opts || {};
    var m = id ? store.memos.filter(function (x) { return x.id === id; })[0] : null;
    if (id && !m) return;
    var origin = opts.origin || (byId('memoSheet') ? 'list' : 'app');
    var init = {
      title: m ? (m.title || '') : '',
      body: m ? (m.body || '') : '',
      pinned: !!(m && m.pinned),
      bookId: m ? (m.bookId || '') : resolveRealBookId(ui.bookId),
      tags: m && m.tags ? m.tags.join(', ') : ''
    };
    memoEditorState = { id: m ? m.id : '', origin: origin, initial: init };
    memoConfirmMode = null;
    var h = '<div class="modal-backdrop memo-backdrop" data-action="modal-close">' +
      '<div class="modal memo-modal memo-editor" id="memoEditor" role="dialog" aria-modal="true" aria-label="' + (m ? '메모 보기 · 수정' : '새 메모') + '">' +
        '<form data-form="memo" data-id="' + (m ? esc(m.id) : '') + '" novalidate autocomplete="off">' +
          '<div class="memo-ed-head">' +
            '<button type="button" class="memo-icon-btn" data-action="memo-close" aria-label="닫기">✕</button>' +
            '<input type="text" class="memo-title-input" name="title" maxlength="120" placeholder="제목 (선택)" value="' + esc(init.title) + '" aria-label="메모 제목" autocomplete="off">' +
            '<button type="submit" class="memo-save-btn">저장</button>' +
          '</div>' +
          '<div class="memo-ed-meta">' +
            '<span class="memo-ed-date" id="memoEdDate">' + (m ? '수정 ' + esc(fmtMemoDate(memoStamp(m))) : '새 메모') + '</span>' +
            (m ? '<button type="button" class="memo-ed-del" data-action="memo-editor-del">삭제</button>' : '') +
          '</div>' +
          '<textarea class="memo-body-input" name="body" placeholder="메모 내용을 입력하세요" aria-label="메모 내용" spellcheck="false">' + esc(init.body) + '</textarea>' +
          '<details class="memo-extra">' +
            '<summary>고정 · 가계부 · 태그</summary>' +
            '<div class="memo-extra-body">' +
              '<label class="row small bold memo-pin" style="cursor:pointer"><input type="checkbox" name="pinned"' + (init.pinned ? ' checked' : '') + '> 상단에 고정</label>' +
              '<div class="memo-extra-grid">' +
                '<div class="field"><label>가계부</label><select class="select" name="bookId">' + optionsHtml(store.books.map(function (b) { return [b.id, displayBookName(b)]; }), init.bookId, '가계부 없음') + '</select></div>' +
                '<div class="field"><label>태그 (쉼표)</label><input class="input" name="tags" value="' + esc(init.tags) + '"></div>' +
              '</div>' +
            '</div>' +
          '</details>' +
          '<div class="memo-confirm hide" id="memoConfirm" role="alertdialog" aria-modal="true" aria-labelledby="memoConfirmTitle">' +
            '<div class="memo-confirm-box">' +
              '<div class="memo-confirm-title" id="memoConfirmTitle"></div>' +
              '<div class="memo-confirm-msg" id="memoConfirmMsg"></div>' +
              '<div class="memo-confirm-btns">' +
                '<button type="button" class="btn sm" data-action="memo-confirm-no">계속 편집</button>' +
                '<button type="button" class="btn sm danger" data-action="memo-confirm-yes" id="memoConfirmYes">닫기</button>' +
              '</div>' +
            '</div>' +
          '</div>' +
        '</form>' +
      '</div></div>';
    openModal(h);
  }

  // ===========================================================================
  // 19. 모달 폼: 자산 / 분류 / 카드 / 고정금액 / 문자규칙 / 예산
  // ===========================================================================
  function openAssetModal(id) {
    var a = id ? assetById(id) : null;
    openModal(
      '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true">' +
        modalHead(a ? '자산 수정' : '자산 추가') +
        '<form data-form="asset" data-id="' + (a ? esc(a.id) : '') + '">' +
          '<div class="form-grid two">' +
            '<div class="field span2"><label>자산 이름</label><input class="input" name="name" maxlength="60" required value="' + esc(a ? a.name : '') + '" placeholder="예: 생활비 통장"></div>' +
            '<div class="field"><label>종류</label><select class="select" name="type">' + optionsHtml(Object.keys(ASSET_TYPE_LABEL).map(function (k) { return [k, ASSET_TYPE_LABEL[k]]; }), a ? a.type : 'bank_account') + '</select></div>' +
            '<div class="field"><label>기관</label><input class="input" name="institution" maxlength="40" value="' + esc(a ? a.institution : '') + '" placeholder="예: 카카오뱅크"></div>' +
            '<div class="field"><label>계좌(마스킹)</label><input class="input" name="accountMasked" maxlength="40" value="' + esc(a ? a.accountMasked : '') + '" placeholder="예: 3333-**-****"></div>' +
            '<div class="field"><label>초기 잔액 (원)</label><input type="number" class="input" name="initialBalance" step="1" value="' + esc(a ? a.initialBalance : 0) + '"></div>' +
            '<div class="field span2"><label>메모</label><input class="input" name="memo" maxlength="120" value="' + esc(a ? a.memo : '') + '"></div>' +
          '</div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
        '</form>' +
      '</div></div>'
    );
  }

  function openCategoryModal(id, presetParent) {
    var c = id ? catById(id) : null;
    var lockedParent = (!c && presetParent) ? String(presetParent) : '';
    var parents = categoryParentOrder(store.categories);
    if (lockedParent && parents.indexOf(lockedParent) < 0) parents.push(lockedParent);
    var parentOpts = parents.map(function (p) { return [p, p]; });
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true"' + (lockedParent ? ' data-cat-preset-parent="' + esc(lockedParent) + '"' : '') + '>' +
      modalHead(c ? '분류 수정' : (lockedParent ? '소분류 추가 · ' + lockedParent : '분류 추가')) +
      '<form data-form="category" data-id="' + (c ? esc(c.id) : '') + '"' + (lockedParent ? ' data-preset-parent="' + esc(lockedParent) + '"' : '') + '>' +
        (lockedParent ? '<p class="note mb8">“' + esc(lockedParent) + '” 대분류에 소분류를 추가합니다.</p>' : '') +
        '<div class="form-grid two">' +
          '<div class="field"><label>대분류</label><input class="input" name="parent" list="parentList" maxlength="40" required value="' + esc(c ? c.parent : lockedParent) + '" placeholder="예: 식비"' + (lockedParent ? ' readonly aria-readonly="true"' : '') + '><datalist id="parentList">' + parentOpts.map(function (p) { return '<option value="' + esc(p[0]) + '"></option>'; }).join('') + '</datalist></div>' +
          '<div class="field"><label>소분류</label><input class="input" name="name" maxlength="40" required value="' + esc(c ? c.name : '') + '" placeholder="예: 마트·장보기"></div>' +
          '<div class="field"><label>구분</label><select class="select" name="kind">' + optionsHtml([['expense', '지출'], ['income', '수입'], ['transfer', '저축'], ['both', '공용']], c ? catEffectiveKind(c) : 'expense') + '</select></div>' +
          '<div class="field"><label>가계부</label><select class="select" name="bookId">' + optionsHtml(store.books.map(function (b) { return [b.id, displayBookName(b)]; }), c ? (c.bookId || '') : '', '모든 가계부 공통') + '</select></div>' +
        '</div>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  function openCardModal(id) {
    var c = id ? cardById(id) : null;
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true">' +
      modalHead(c ? '카드 수정' : '카드 추가') +
      '<form data-form="card" data-id="' + (c ? esc(c.id) : '') + '">' +
        '<div class="form-grid two">' +
          '<div class="field"><label>카드 이름</label><input class="input" name="name" maxlength="60" required value="' + esc(c ? c.name : '') + '" placeholder="예: 은호네이버"></div>' +
          '<div class="field"><label>발급사</label><select class="select" name="issuer">' + optionsHtml(ISSUERS.map(function (x) { return [x, x]; }), c ? c.issuer : '신한') + '</select></div>' +
          '<div class="field"><label>종류</label><select class="select" name="type">' + optionsHtml(Object.keys(CARD_TYPE_LABEL).map(function (k) { return [k, CARD_TYPE_LABEL[k]]; }), c ? c.type : 'credit') + '</select></div>' +
          '<div class="field"><label>끝 4자리 (선택)</label><input class="input" name="last4" maxlength="4" pattern="[0-9]{0,4}" value="' + esc(c ? c.last4 : '') + '" placeholder="1234"></div>' +
          '<div class="field"><label>기본 가계부 (문자 인식 시 귀속)</label><select class="select" name="defaultBookId">' + optionsHtml(store.books.map(function (b) { return [b.id, displayBookName(b)]; }), c ? c.defaultBookId : resolveRealBookId(ui.bookId), '기본 가계부 사용') + '</select></div>' +
          '<div class="field"><label>월 실적 목표 (원)</label><input type="number" class="input" name="monthlyTarget" step="1000" value="' + esc(c ? c.monthlyTarget : 0) + '"></div>' +
          '<div class="field"><label>실적 기간 시작일</label><input type="number" class="input" name="perfStartDay" min="1" max="31" value="' + esc(c ? c.perfStartDay : 1) + '"></div>' +
          '<div class="field"><label>결제일</label><input type="number" class="input" name="paymentDay" min="1" max="31" value="' + esc(c && c.paymentDay ? c.paymentDay : '') + '"></div>' +
          '<label class="row small bold span2" style="cursor:pointer"><input type="checkbox" name="instant"' + (c && c.instant ? ' checked' : '') + '> 즉시결제 카드 (카드 화면의 “즉시결제 정산판”에 표시)</label>' +
          '<div class="field"><label>정산 출금 계좌</label><select class="select" name="settlementAssetId">' + assetOptionsHtml(c ? c.settlementAssetId : '', '계좌 없음') + '</select></div>' +
          '<div class="field"><label>정산일</label><input type="number" class="input" name="settlementDay" min="1" max="31" value="' + esc(c && c.settlementDay ? c.settlementDay : '') + '"></div>' +
          '<div class="field"><label>색상</label><select class="select" name="color">' + optionsHtml(PALETTE.map(function (p, i) { return [p, '색상 ' + (i + 1)]; }), c ? c.color : PALETTE[0]) + '</select></div>' +
          '<div class="field"><label>메모</label><input class="input" name="memo" maxlength="120" value="' + esc(c ? c.memo : '') + '"></div>' +
        '</div>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  function syncWelfareModalFields(form, sourceName) {
    var limEl = form.querySelector('[name="annualLimit"]');
    var usedEl = form.querySelector('[name="baselineUsed"]');
    var remEl = form.querySelector('[name="baselineRemaining"]');
    if (!limEl || !usedEl || !remEl) return;
    var toNum = function (v) { return Math.max(0, Math.round(Number(String(v == null ? '' : v).replace(/[^0-9.-]/g, '')) || 0)); };
    var lim = toNum(limEl.value);
    if (sourceName === 'baselineRemaining') {
      usedEl.value = String(Math.max(0, lim - toNum(remEl.value)));
    } else {
      remEl.value = String(Math.max(0, lim - toNum(usedEl.value)));
    }
  }

  function openWelfareModal(cardId) {
    var c = cardId ? cardById(cardId) : null;
    if (!c) return;
    var mapW = welfareCardsMap();
    var hasOwn = !!(mapW[c.id] && typeof mapW[c.id] === 'object');
    var cfg;
    if (hasOwn) cfg = normalizeWelfareConfig(mapW[c.id]);
    else if (isWelfareDefaultCard(c)) cfg = normalizeWelfareConfig(welfareDefaults());
    else cfg = normalizeWelfareConfig({ enabled: false, annualLimit: 3500000, resetMonth: 1, baselineDate: null, baselineUsed: 0 });
    var baselineRem = Math.max(0, cfg.annualLimit - cfg.baselineUsed);
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true" id="welfareModal" data-card-id="' + esc(c.id) + '">' +
      modalHead('복지카드 설정 · ' + c.name) +
      '<form data-form="welfare" data-card-id="' + esc(c.id) + '">' +
        '<label class="row small bold wf-enabled-row" style="cursor:pointer"><input type="checkbox" name="enabled"' + (cfg.enabled ? ' checked' : '') + '> <span>복지카드 연간 한도 사용 (카드 탭에 잔액 게이지 표시)</span></label>' +
        '<div class="form-grid two mt8">' +
          '<div class="field"><label>연간 한도 (원)</label><input type="number" class="input" name="annualLimit" min="0" step="1000" inputmode="numeric" value="' + esc(cfg.annualLimit) + '"></div>' +
          '<div class="field"><label>리셋 기준 월 (1~12)</label><input type="number" class="input" name="resetMonth" min="1" max="12" value="' + esc(cfg.resetMonth) + '"><span class="hint">매년 이 달 1일에 한도가 새로 시작됩니다 (기본 1월)</span></div>' +
          '<div class="field"><label>기준일 (선택)</label><input type="date" class="input" name="baselineDate" value="' + esc(cfg.baselineDate || '') + '"><span class="hint">이 날까지의 사용액을 기사용액으로 보정합니다</span></div>' +
          '<div class="field"><label>기준일 기사용액 (원)</label><input type="number" class="input" name="baselineUsed" min="0" step="1" inputmode="numeric" value="' + esc(cfg.baselineUsed) + '"></div>' +
          '<div class="field"><label>기준일 잔여액 (원)</label><input type="number" class="input" name="baselineRemaining" min="0" step="1" inputmode="numeric" value="' + esc(baselineRem) + '"><span class="hint">기사용액과 잔여액 중 하나를 고치면 다른 쪽이 한도 − 값으로 자동 계산됩니다</span></div>' +
        '</div>' +
        '<p class="note mt8">기준일이 있는 해에는 “기준일 기사용액 + 기준일 이후 카드 결제”로 차감하고, 다음 해가 되면 0원부터 새 한도로 다시 시작합니다. 체크를 끄고 저장하면 카드 탭의 복지카드 표시가 사라집니다.</p>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  function calcKeyButtonsHtml() {
    return [['1', '1'], ['2', '2'], ['3', '3'], ['÷', '÷'], ['⌫', '⌫'],
            ['4', '4'], ['5', '5'], ['6', '6'], ['×', '×'], ['C', 'C'],
            ['7', '7'], ['8', '8'], ['9', '9'], ['-', '-'], ['=', '='],
            ['.', '.'], ['0', '0'], ['00', '00'], ['+', '+'], ['OK', 'OK']].map(function (k) {
      return '<button type="button" class="calc-key" data-action="calc-key" data-key="' + esc(k[0]) + '" aria-label="' + esc(k[0] === 'OK' ? '확인' : k[0]) + '">' + esc(k[1]) + '</button>';
    }).join('');
  }

  function openRecurringModal(id) {
    var r = id ? store.recurring.filter(function (x) { return x.id === id; })[0] : null;
    var startMk = r && r.startMonth ? String(r.startMonth).slice(0, 7) : ui.month;
    var endMk = r && r.endMonth ? String(r.endMonth).slice(0, 7) : '';
    var kind = r && r.kind ? r.kind : 'expense';
    var cat = r && r.categoryId ? catById(r.categoryId) : null;
    var catLbl = cat ? ((PARENT_EMOJI[cat.parent] || '📌') + ' ' + cat.parent + ' · ' + cat.name) : '분류 선택';
    var cardObj = r && r.cardId ? cardById(r.cardId) : null;
    var cardText = cardObj ? cardObj.name : '';
    var assetObj = r && r.assetId ? assetById(r.assetId) : null;
    var assetText = assetObj ? assetObj.name : '자산 없음';
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal tx-modal" id="recModal" role="dialog" aria-modal="true" data-rec-mode="' + (r ? 'edit' : 'add') + '">' +
      modalHead(r ? '고정 금액 수정' : '고정 금액 추가') +
      '<div class="tx-pull-hint"><span class="tph-ic">↓</span><span>아래로 당겨서 닫기</span></div>' +
      '<form data-form="recurring" id="recForm" data-id="' + (r ? esc(r.id) : '') + '" novalidate>' +
        '<div class="seg mb12">' +
          ['expense', 'income', 'transfer'].map(function (k) {
            return '<button type="button" class="seg-btn' + (kind === k ? ' active' : '') + '" data-action="tx-kind" data-kind="' + k + '">' + KIND_LABEL[k] + '</button>';
          }).join('') +
        '</div>' +
        '<input type="hidden" name="kind" value="' + esc(kind) + '">' +
        '<div class="form-grid two tx-datetime">' +
          '<div class="field"><label>금액 (원)</label><input type="text" class="input tx-amount-input" name="amount" inputmode="none" placeholder="0" value="' + esc(r ? fmtNum(r.amount) : '') + '" required autocomplete="off"></div>' +
          '<div class="field"><label>가계부</label><select class="select" name="bookId">' + bookOptionsHtml(r ? r.bookId : BOOK_FIXED) + '</select></div>' +
        '</div>' +
        '<div class="mt8">' +
          '<div class="field field-category"><label class="cat-field-label">' + (kind === 'transfer' ? '저축 분류' : '분류') + '</label>' +
            '<button type="button" class="tx-pick-field" data-action="open-picker" data-picker="category"><span class="tx-pick-label">' + esc(catLbl) + '</span><span class="chev" aria-hidden="true">⌄</span></button>' +
            '<select class="select native-hidden" name="categoryId" aria-hidden="true" tabindex="-1">' + categoryOptionsHtml(r ? r.categoryId : '') + '</select>' +
            '<div class="tx-cat-quick' + (kind === 'transfer' ? '' : ' hide') + '" role="group" aria-label="저축 분류 빠른 선택">' + savingsQuickChipsHtml(r ? r.categoryId : '') + '</div>' +
          '</div>' +
        '</div>' +
        '<div class="form-grid two tx-datetime mt8">' +
          '<div class="field"><label>매월 반영일</label><input type="number" class="input" name="dayOfMonth" min="1" max="31" required value="' + esc(r ? r.dayOfMonth : 1) + '"><span class="hint">31일 설정 시 짧은 달은 말일(28/29/30일)로 자동 보정</span></div>' +
          '<div class="field"><label>반복 주기 (개월)</label><input type="number" class="input" name="intervalMonths" min="1" max="24" value="' + esc(r ? (r.intervalMonths || 1) : 1) + '"><span class="hint">1 = 매월, 2 = 격월 …</span></div>' +
        '</div>' +
        '<div class="form-grid two tx-datetime mt8">' +
          '<div class="field"><label>시작 월</label><input type="month" class="input" name="startMonth" value="' + esc(startMk) + '"></div>' +
          '<div class="field"><label>종료 월 (선택)</label><input type="month" class="input" name="endMonth" value="' + esc(endMk) + '"><span class="hint">비우면 계속 반복</span></div>' +
        '</div>' +
        '<div class="form-grid two mt8">' +
          '<div class="field span2"><label>이름 (가맹점/제목)</label><input class="input" name="name" maxlength="80" required value="' + esc(r ? r.name : '') + '" placeholder="예: 종신보험 / 코스트코 연회비"></div>' +
          '<div class="field field-asset"><label>자산 / 계좌</label>' +
            '<button type="button" class="tx-pick-field" data-action="open-picker" data-picker="asset" data-placeholder="자산 없음"><span class="tx-pick-label">' + esc(assetText) + '</span><span class="chev" aria-hidden="true">⌄</span></button>' +
            '<select class="select native-hidden" name="assetId" aria-hidden="true" tabindex="-1">' + assetOptionsHtml(r ? r.assetId : '', '자산 없음') + '</select>' +
          '</div>' +
          '<div class="field field-card"><label>카드</label>' +
            '<button type="button" class="tx-pick-field tx-card-pickfield" data-action="open-picker" data-picker="card" aria-label="카드 선택"><span class="tx-pick-label">' + esc(cardText || '카드 선택') + '</span><span class="chev" aria-hidden="true">⌄</span></button>' +
            '<input type="hidden" name="cardName" value="' + esc(cardText) + '">' +
            '<select class="select native-hidden" name="cardId" aria-hidden="true" tabindex="-1">' + cardOptionsHtml(r ? r.cardId : '') + '</select>' +
          '</div>' +
          '<div class="field field-transfer"><label>저축 도착 계좌 (선택)</label><select class="select" name="toAssetId">' + assetOptionsHtml(r ? r.toAssetId : '', '선택 안 함') + '</select></div>' +
          '<div class="field span2"><label>태그 (쉼표)</label><input class="input" name="tags" value="' + esc(r && r.tags ? r.tags.join(', ') : '') + '"></div>' +
          '<div class="field span2"><label>메모</label><input class="input" name="memo" maxlength="120" value="' + esc(r ? r.memo : '') + '"></div>' +
        '</div>' +
        '<div class="rec-toggles mt8">' +
          '<label class="row small bold rec-toggle-lbl" style="cursor:pointer"><input type="checkbox" name="autoPost"' + (r && r.autoPost ? ' checked' : '') + '> 자동 반영</label>' +
          '<label class="row small bold rec-toggle-lbl" style="cursor:pointer"><input type="checkbox" name="active"' + (r ? (r.active !== false ? ' checked' : '') : ' checked') + '> 사용 중</label>' +
        '</div>' +
        '<p class="note mt4">자동 반영을 켜면 로그인·데이터 로드·월 전환 시 반영일이 지나면 자동으로 거래를 생성합니다. 사용 중을 끄면 이 규칙을 건너뜁니다.</p>' +
        '<div class="entry-keypad tx-edit-keypad hide" id="recKeypad">' +
          '<div class="calc-mini"><span class="calc-preview" id="recPreview">0</span><span class="small muted">금액 계산기</span></div>' +
          '<div class="calc-grid">' + calcKeyButtonsHtml() + '</div>' +
        '</div>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot">' +
          (r ? '<button type="button" class="btn danger" data-action="rec-delete" data-id="' + esc(r.id) + '" style="margin-right:auto">삭제</button>' : '') +
          '<button type="button" class="btn" data-action="modal-close">취소</button>' +
          '<button type="submit" class="btn primary">' + (r ? '수정 저장' : '추가 저장') + '</button>' +
        '</div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
    var form = byId('recForm');
    if (form) {
      form.setAttribute('data-initial-kind', kind);
      form.setAttribute('data-initial-cat', r ? (r.categoryId || '') : '');
      recCalcInit(); syncTxnForm(form);
    }
  }

  function openSmsRuleModal(id) {
    var r = id ? store.smsRules.filter(function (x) { return x.id === id; })[0] : null;
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true" id="smsRuleModal">' +
      modalHead(r ? '제외 규칙 수정' : '제외 규칙 추가') +
      '<form data-form="sms-rule" data-id="' + (r ? esc(r.id) : '') + '">' +
        '<div class="form-grid two">' +
          '<div class="field span2"><label>이름</label><input class="input" name="name" maxlength="80" value="' + esc(r ? r.name : '') + '" placeholder="예: 정수기 렌탈 문자 제외"></div>' +
          '<div class="field"><label>매치 방식</label><select class="select" name="matchMode">' + optionsHtml([['contains', '포함 (contains)'], ['regex', '정규식 (regex)'], ['prefix', '시작 (prefix)']], r ? r.matchMode : 'contains') + '</select></div>' +
          '<div class="field"><label>패턴 (찾을 문구)</label><input class="input" name="pattern" maxlength="200" required value="' + esc(r ? r.pattern : '') + '" placeholder="예: 정수기"></div>' +
          '<div class="field"><label>우선순위 (낮을수록 먼저)</label><input type="number" class="input" name="priority" min="1" max="999" value="' + esc(r ? r.priority : 100) + '"></div>' +
          '<div class="field span2"><label>메모</label><input class="input" name="note" maxlength="120" value="' + esc(r ? r.note : '') + '"></div>' +
        '</div>' +
        '<p class="note mt8">이 규칙에 걸리는 문자는 가계부에 기록하지 않고 건너뜁니다. <b>제목 치환 · 가계부 이동 · 분류 자동 지정</b>은 위의 <b>문자 자동화 규칙</b>에서 한 번에 설정하세요.</p>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  function openSmsUnifiedModal(uid) {
    var groups = smsUnifiedGroups();
    var g = null;
    for (var i = 0; i < groups.length; i++) { if (groups[i].uid === uid) { g = groups[i]; break; } }
    var books = (store.books || []).filter(function (b) { return b.active !== false; }).slice().sort(function (a, b) { return (a.sortOrder || 0) - (b.sortOrder || 0); });
    var cats = (store.categories || []).filter(function (c) { return c && c.id && c.active !== false && !isSavingsCategory(c); });
    var byParent = categoryGroupsMap(cats);
    var parents = categoryParentOrder(cats);
    var catOpt = '<option value="">변경 안 함</option>';
    parents.forEach(function (p) {
      catOpt += '<optgroup label="' + esc(p) + '">';
      byParent[p].slice().sort(categorySortCmp).forEach(function (c) {
        catOpt += '<option value="' + esc(c.id) + '"' + (g && g.categoryId === c.id ? ' selected' : '') + '>' + esc(p + ' > ' + c.name) + '</option>';
      });
      catOpt += '</optgroup>';
    });
    var bookOpt = '<option value="">변경 안 함</option>' + books.map(function (b) {
      return '<option value="' + esc(b.id) + '"' + (g && g.bookId === b.id ? ' selected' : '') + '>' + esc(displayBookName(b)) + '</option>';
    }).join('');
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal" role="dialog" aria-modal="true" id="smsUnifiedModal">' +
      modalHead(g ? '문자 자동화 규칙 수정' : '문자 자동화 규칙 추가') +
      '<form data-form="sms-unified" id="smsUnifiedForm" data-uid="' + esc(g ? g.uid : '') + '" novalidate>' +
        '<div class="field"><label>키워드 (문자에 이 단어가 오면 — 필수 · 여러 개는 쉼표로)</label><input class="input" name="keyword" maxlength="200" required value="' + esc(g ? (g.keywords && g.keywords.length ? g.keywords.join(', ') : g.keyword) : '') + '" placeholder="예: 에버온, 차지비"></div>' +
        '<p class="note mt4">여러 키워드는 <b>쉼표(,)</b>로 구분해 한 번에 넣을 수 있어요 — 예: <code>의원, 병원</code> → 둘 중 하나만 문자에 들어와도 같은 제목 치환·가계부 이동·분류가 적용됩니다.</p>' +
        '<div class="field mt8"><label>제목 치환 (선택 — 가맹점/제목을 이렇게 바꿔 표시)</label><input class="input" name="replacement" maxlength="200" value="' + esc(g ? g.replace : '') + '" placeholder="예: 전기차 충전 (비우면 제목 변경 안 함)"></div>' +
        '<div class="field mt8"><label>가계부 이동 (선택)</label><select class="select" name="bookId">' + bookOpt + '</select></div>' +
        '<div class="field mt8"><label>분류 자동 지정 (선택)</label><select class="select" name="categoryId">' + catOpt + '</select></div>' +
        '<label class="row small bold mt8" style="cursor:pointer"><input type="checkbox" name="active"' + (!g || g.active ? ' checked' : '') + '> 사용 (끄면 이 규칙을 건너뜁니다)</label>' +
        '<p class="note mt8">키워드와 함께 <b>제목 치환 · 가계부 이동 · 분류 자동 지정</b> 중 <b>하나 이상</b>만 채워도 됩니다. 예: <code>에버온</code> → 제목 <code>전기차 충전</code> / <code>공용</code> / <code>교통 &gt; 전기차 충전비</code>. 제목을 바꿔도 같은 키워드로 가계부 이동·분류가 함께 매칭됩니다. 키워드가 여러 개면 <code>의원, 병원</code>처럼 쉼표로 구분해 넣으세요.</p>' +
        (g && g.replaceRule && (g.replaceRule.matchMode === 'regex' || (g.replaceRule.targetField || 'raw') !== 'merchant')
          ? '<p class="note mt4">고급 설정 유지: 매치 방식 <code>' + esc(g.replaceRule.matchMode || 'contains') + '</code> · 치환 대상 <code>' + esc(SMS_TARGET_LABEL[g.replaceRule.targetField || 'raw'] || g.replaceRule.targetField || 'raw') + '</code></p>' : '') +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  function openBudgetModal(id) {
    var b = id ? store.budgets.filter(function (x) { return x.id === id; })[0] : null;
    var isTotal = b && !b.categoryId;
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' +
      modalHead(b ? '예산 수정' : '예산 항목 추가') +
      '<form data-form="budget" data-id="' + (b ? esc(b.id) : '') + '">' +
        '<div class="stack">' +
          '<div class="field"><label>가계부</label><select class="select" name="bookId">' + bookOptionsHtml(b ? b.bookId : resolveRealBookId(ui.bookId)) + '</select></div>' +
          '<div class="field"><label>대상</label><select class="select" name="categoryId"' + (isTotal ? ' disabled' : '') + '>' + optionsHtml(categoryListInDisplayOrder(store.categories.filter(function (c) { return c.kind !== 'income'; })).map(function (c) { return [c.id, c.parent + ' · ' + c.name]; }), b && b.categoryId ? b.categoryId : '', '총 예산 (분류 전체)') + '</select><span class="hint">“총 예산”을 고르면 가계부 전체 예산이 됩니다.</span></div>' +
          '<div class="field"><label>금액 (원)</label><input type="number" class="input" name="amount" min="0" step="1000" required value="' + esc(b ? b.amount : '') + '"></div>' +
        '</div>' +
        '<p class="note mt8">반영 월: ' + esc(monthLabel(ui.month)) + ' (상단 월 이동으로 바꾼 뒤 추가하세요)</p>' +
        '<div class="form-error alert err mt8 hide"></div>' +
        '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button>' + (b && b.categoryId ? '<button type="button" class="btn danger" data-action="budget-delete" data-id="' + esc(b.id) + '">삭제</button>' : '') + '<button type="submit" class="btn primary">저장</button></div>' +
      '</form>' +
    '</div></div>';
    openModal(h);
  }

  // ===========================================================================
  // 20. SMS 파서 JS 포트 (parser.ts 와 동일 규칙) — 문자 테스터용
  // ===========================================================================
  var SmsJs = (function () {
    // parser.ts 와 동일: '카드' 생략형(현대 네이버/현대 체크/현대 에너지, 신한 승인 등)과 서브 카드명 인식
    var SUB_CARD_SRC = '네이버\\s*페이|네이버|에너지|롯데';
    var CARD_KIND_SRC = '체크카드|체크|신용카드|신용|법인카드|법인';
    var APPROVAL_SRC = '승인\\s*취소|승인취소|결제\\s*취소|결제취소|승인|결제|취소';
    var LAST4_TOKEN_SRC = '[\\(\\[\\{]?\\d{4}[\\)\\]\\}]?\\s*\\*?';
    function omittedCardSrc(alias) {
      return '(?:' + alias + ')\\s*(?:(?:' + CARD_KIND_SRC + ')\\s*)?(?:(?:' + SUB_CARD_SRC + ')\\s*)?(?:' + LAST4_TOKEN_SRC + ')?\\s*(?:' + APPROVAL_SRC + ')';
    }
    function cardIssuerRe(alias) {
      return new RegExp('(?:(?:' + alias + ')\\s*카드|' + omittedCardSrc(alias) + '|\\[\\s*(?:' + alias + ')\\s*\\])', 'i');
    }
    var KB_ALIAS_SRC = 'KB\\s*국민|KB';
    var NH_ALIAS_SRC = 'NH\\s*농협|농협|NH';
    var CARD_ISSUERS = [
      ['네이버페이', /네이버\s*페이|N\s*pay/i, '네이버\\s*페이|N\\s*pay'],
      ['신한', cardIssuerRe('신한'), '신한'],
      ['삼성', cardIssuerRe('삼성'), '삼성'],
      ['현대', cardIssuerRe('현대'), '현대'],
      ['KB국민', new RegExp('(?:KB\\s*국민\\s*카드|국민\\s*카드|KB\\s*카드|' + omittedCardSrc(KB_ALIAS_SRC) + '|\\[\\s*(?:' + KB_ALIAS_SRC + ')\\s*\\])', 'i'), KB_ALIAS_SRC],
      ['롯데', cardIssuerRe('롯데'), '롯데'],
      ['NH농협', cardIssuerRe(NH_ALIAS_SRC), NH_ALIAS_SRC],
      ['하나', cardIssuerRe('하나'), '하나'],
      ['우리', cardIssuerRe('우리'), '우리']
    ];
    var BANK_ISSUERS = [
      ['신한은행', /신한\s*은행/], ['국민은행', /KB\s*국민\s*은행|국민\s*은행/i], ['하나은행', /하나\s*은행/], ['우리은행', /우리\s*은행/],
      ['농협은행', /NH\s*농협\s*은행|농협\s*은행/i], ['카카오뱅크', /카카오\s*뱅크/], ['토스뱅크', /토스\s*뱅크/]
    ];
    var KEYWORD_WORDS = /(?:승인\s*취소|승인취소|결제\s*취소|결제취소|승인|결제|취소|일시불|할부\s*\d{1,2}\s*개월|체크|신용|포인트|적립|사용|완료|안내|감사합니다|고객센터|문의|Web\s*발신|Web\s*발송|자동\s*이체|이체|잔액|누적|한도|가용|잔여)/gi;
    var STRUCTURAL_RE = /(?:일시불|할부\s*\d{1,2}\s*개월|부분\s*무이자\s*\d{1,2}\s*개월|(?:\d{1,3}(?:,\d{3})+|\d+)\s*원|\d{1,2}\s*[\/.]\s*\d{1,2}\s+\d{1,2}:\d{2}|\d{1,2}:\d{2})/g;

    function normText(input) {
      var s = typeof input === 'string' ? input : '';
      s = s.replace(/\u00a0/g, ' ').replace(/[\u200b\u200c\u200d\ufeff]/g, '');
      s = s.replace(/[\uff10-\uff19]/g, function (ch) { return String.fromCharCode(ch.charCodeAt(0) - 0xfee0); });
      s = s.replace(/\uff1a/g, ':').replace(/\r\n?/g, '\n');
      return s.trim();
    }
    function kstParts(d) {
      var t = new Date(d.getTime() + 9 * 3600000);
      return { y: t.getUTCFullYear(), mo: t.getUTCMonth() + 1, d: t.getUTCDate() };
    }
    function extractAmount(text) {
      var masked = [];
      var maskRe = /(?:잔액|누적|한도|가용|잔여|포인트|캐시백|할인|적립)[^\d]{0,8}(\d{1,3}(?:,\d{3})+|\d+)\s*원/g;
      var mm;
      while ((mm = maskRe.exec(text)) !== null) masked.push([mm.index, mm.index + mm[0].length]);
      var amtRe = /(\d{1,3}(?:,\d{3})+|\d+)\s*원/g;
      var m;
      while ((m = amtRe.exec(text)) !== null) {
        var start = m.index;
        var skip = false;
        for (var i = 0; i < masked.length; i++) { if (start >= masked[i][0] && start < masked[i][1]) skip = true; }
        if (skip) continue;
        var v = Number(m[1].replace(/,/g, ''));
        if (isFinite(v) && v > 0 && v < 1000000000) return v;
      }
      return null;
    }
    function extractDateTime(text, receivedAt) {
      var kst = kstParts(receivedAt);
      var year = null, month = null, day = null, m;
      m = text.match(/(\d{4})\s*[.\/-]\s*(\d{1,2})\s*[.\/-]\s*(\d{1,2})/);
      if (m) { year = Number(m[1]); month = Number(m[2]); day = Number(m[3]); }
      if (month === null) { m = text.match(/(\d{1,2})\s*월\s*(\d{1,2})\s*일/); if (m) { month = Number(m[1]); day = Number(m[2]); } }
      if (month === null) { m = text.match(/(?:^|[^\d])(\d{1,2})\s*[\/.]\s*(\d{1,2})(?=\s|$|\()/); if (m) { month = Number(m[1]); day = Number(m[2]); } }
      var time = null;
      var tm = text.match(/(?:^|[^\d])(\d{1,2}):(\d{2})(?:[^\d]|$)/);
      if (tm) { var hh = Number(tm[1]), mi = Number(tm[2]); if (hh >= 0 && hh <= 23 && mi >= 0 && mi <= 59) time = pad2(hh) + ':' + pad2(mi); }
      var valid = month !== null && day !== null && month >= 1 && month <= 12 && day >= 1 && day <= 31;
      if (!valid) return { date: kst.y + '-' + pad2(kst.mo) + '-' + pad2(kst.d), time: time };
      if (year === null) {
        year = kst.y;
        var cand = Date.UTC(year, month - 1, day);
        var recv = Date.UTC(kst.y, kst.mo - 1, kst.d);
        if (cand - recv > 2 * 86400000) year -= 1;
      }
      return { date: year + '-' + pad2(month) + '-' + pad2(day), time: time };
    }
    function extractLast4(text) {
      var m = text.match(/\((\d{4})[)\-*]/); if (m) return m[1];
      m = text.match(/(?:^|[^\d])(\d{4})\s*\*/); if (m) return m[1];
      m = text.match(/\*\s*(\d{4})(?!\d)/); if (m) return m[1];
      m = text.match(/(?:^|[^\d])(\d{4})-\*{2,4}/); if (m) return m[1];
      m = text.match(/(?:^|[^\d])(\d{4})\s*(?:승인|결제|취소)/); if (m) return m[1]; // 삼성4050승인
      return null;
    }
    function extractInstallment(text) {
      if (/일시불/.test(text)) return '일시불';
      var m = text.match(/할부\s*(\d{1,2})\s*개월/); if (m) return '할부 ' + Number(m[1]) + '개월';
      m = text.match(/부분\s*무이자\s*(\d{1,2})\s*개월/); if (m) return '부분무이자 ' + Number(m[1]) + '개월';
      if (/무이자\s*할부/.test(text)) return '무이자할부';
      return null;
    }
    function protectMaskedTokens(s) {
      var saved = [];
      var out = String(s).replace(/[^\s()[\]]*\*[^\s()[\]]*/g, function (tok) {
        // '(7*1*)'·'7**1*' 같은 마스킹 카드번호(숫자·*만)는 보관하지 않고 아래 제거 규칙에 맡긴다.
        if (/^[\d*]+$/.test(tok)) return tok;
        if (!(tok.indexOf('**') >= 0 || (tok.indexOf('-') >= 0 && /\d/.test(tok)))) return tok;
        saved.push(tok);
        return '\u0000' + (saved.length - 1) + '\u0000';
      });
      return { text: out, saved: saved };
    }
    function restoreMaskedTokens(s, saved) {
      if (!saved || !saved.length) return s;
      return String(s).replace(/\u0000(\d+)\u0000/g, function (_m, i) { return saved[Number(i)] || ''; });
    }
    function cleanMerchant(raw) {
      var s = ' ' + raw + ' ';
      s = s.replace(/\r?\n/g, ' ');
      var masked = protectMaskedTokens(s);
      s = masked.text;
      s = s.replace(/(승인|결제)\s+([가-힣]{2,4})\s*님?(?=\s+(?:\d{2,4}\s*\*|\*+\d{1,4}|[\d,]+\s*원))/g, '$1 ');
      s = s.replace(/\[[^\]]*\]/g, ' ');
      s = s.replace(/\(주\)|\(유\)|㈜/g, ' ');
      s = s.replace(/\(\s*승인\s*\)|\(\s*취소\s*\)/g, ' ');
      s = s.replace(/\(\s*\d+\s*건\s*\)/g, ' '); // '46,510원(1건) 승인' 건수 표기
      s = s.replace(/엘지\s*헬로\s*비전\s*(?:카드)?\s*\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/g, ' '); // 롯데 제휴 카드 라인 '엘지헬로비전(7*1*)' — 한글 표기만 인식(영문 'LG헬로비전' 제외)
      s = s.replace(/\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/g, ' '); // '(7*1*)' '(1234)' 괄호 마스킹 카드번호
      s = s.replace(/(?:^|\s)\d{2,4}\s*\*+\s*\d{0,4}(?=\s|$)/g, ' ');
      s = s.replace(/\*+\s*\d{2,4}(?=\s|$)/g, ' ');
      s = s.replace(/[가-힣]{1,3}\*[가-힣]{0,2}님?/g, ' ');
      s = s.replace(/(?:신한카드|삼성카드|현대카드|KB\s*국민카드|국민카드|KB카드|롯데카드|NH\s*농협카드|농협카드|NH카드|하나카드|우리카드|네이버\s*페이|N\s*pay)/gi, ' ');
      s = s.replace(/(?:신한은행|KB\s*국민은행|국민은행|하나은행|우리은행|NH\s*농협은행|농협은행|카카오뱅크|토스뱅크)/gi, ' ');
      s = s.replace(KEYWORD_WORDS, ' ');
      s = s.replace(/\d{4}\s*[.\/-]\s*\d{1,2}\s*[.\/-]\s*\d{1,2}/g, ' ');
      s = s.replace(/\d{1,2}\s*월\s*\d{1,2}\s*일/g, ' ');
      s = s.replace(/\d{1,2}\s*[\/.]\s*\d{1,2}/g, ' ');
      s = s.replace(/\d{1,2}:\d{2}/g, ' ');
      s = s.replace(/총\s*[\d,]+\s*원/g, ' '); // '총3,490,125원' 하나카드 누적 사용액 표기
      s = s.replace(/[\d,]+\s*원/g, ' ');
      s = s.replace(/\b\d{4,}\b/g, ' ');
      s = s.replace(/(?:^|\s)님(?=\s|$)/g, ' ');
      s = s.replace(/[\s:,.·\-_/\\|]+/g, ' ').trim();
      s = restoreMaskedTokens(s, masked.saved).trim();
      if (s.replace(/[^가-힣a-zA-Z0-9]/g, '').length < 2) return '';
      return s.slice(0, 80);
    }
    function extractMerchant(text) {
      // "잔액 1,250,000원" · "누적 2,000,000원" · "총3,490,125원 잔여9,875원" 같은 꼬리 요약 문구를 먼저 잘라낸다.
      // (parser.ts stripSummaryTail 과 동일: 문장 맨 앞 금액은 자르지 않고 뒤쪽 요약 문구만 반복 제거)
      var source = String(text || '').trim();
      var summaryRe = /\s*(?:총|잔액|누적|한도|가용|잔여|캐시백|적립)\s*[:：]?\s*[\d,]+\s*원.*$/;
      for (var si = 0; si < 4; si++) {
        var sm = summaryRe.exec(source);
        if (!sm || sm.index === 0) break;
        source = source.slice(0, sm.index).trim();
      }
      var lastEnd = 0, m;
      STRUCTURAL_RE.lastIndex = 0;
      while ((m = STRUCTURAL_RE.exec(source)) !== null) {
        var end = m.index + m[0].length;
        if (end > lastEnd) lastEnd = end;
      }
      if (lastEnd > 0) {
        var rawTail = source.slice(lastEnd);
        var tail = cleanMerchant(rawTail);
        if (tail) return tail;
        // '11/26 23:32 네이버페이'처럼 구조 토큰 뒤 꼬리가 결제 브랜드명(가맹점)뿐이면
        // 카드사 단어 제거 규칙에 지워지지 않도록 가맹점으로 살린다.
        if (/(?:^|[^가-힣a-zA-Z0-9])(?:네이버\s*페이|N\s*pay)(?=\s|$)/i.test(rawTail)) return '네이버페이';
      }
      var whole = cleanMerchant(source);
      return whole || null;
    }
    function escapeRegExp(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
    // parser.ts 의 containsPatternRegex 와 동일: 특수문자(*, -, 등)는 리터럴, 대소문자·공백 무시
    function containsPatternRegex(pattern) {
      var chars = String(pattern == null ? '' : pattern).replace(/\s+/g, '').split('');
      if (!chars.length) return null;
      try { return new RegExp(chars.map(escapeRegExp).join('\\s*'), 'gi'); } catch (e) { return null; }
    }
    function ruleMatches(text, rule) {
      var mode = rule.matchMode || 'contains';
      try {
        if (mode === 'contains') { var re = containsPatternRegex(rule.pattern); return !!re && re.test(text); }
        if (mode === 'prefix') return String(text).toLowerCase().indexOf(String(rule.pattern).toLowerCase()) === 0;
        return new RegExp(rule.pattern).test(text);
      } catch (e) { return false; }
    }
    function applyReplace(text, rule) {
      var rep = rule.replacement == null ? '' : rule.replacement;
      var mode = rule.matchMode || 'contains';
      try {
        if (mode === 'contains') {
          var re = containsPatternRegex(rule.pattern);
          return { text: re ? text.replace(re, function () { return rep; }) : text };
        }
        if (mode === 'prefix') return { text: text.toLowerCase().indexOf(String(rule.pattern).toLowerCase()) === 0 ? rep + text.slice(rule.pattern.length) : text };
        return { text: text.replace(new RegExp(rule.pattern, 'g'), rep) };
      } catch (e) { return { text: text, warning: '잘못된 정규식 규칙(' + (rule.name || rule.pattern) + '): ' + e }; }
    }
    function issuerKey(v) { return String(v || '').replace(/\s+/g, '').replace(/카드$/, '').replace(/은행$/, '').toLowerCase(); }
    function normalizeSubCard(v) { return String(v || '').replace(/\s+/g, '').replace(/페이$/, '').replace(/카드$/, '').toLowerCase(); }
    function detectSubCard(text, aliases) {
      var after = new RegExp('(?:' + aliases + ')\\s*(?:카드)?\\s*(?:(?:' + CARD_KIND_SRC + ')\\s*)?(' + SUB_CARD_SRC + ')\\s*(?:(?:' + LAST4_TOKEN_SRC + ')\\s*)?(?:' + APPROVAL_SRC + ')', 'i');
      var m = after.exec(text);
      if (m) return normalizeSubCard(m[1]);
      var before = new RegExp('(' + SUB_CARD_SRC + ')\\s*(?:' + aliases + ')\\s*카드', 'i');
      m = before.exec(text);
      if (m) return normalizeSubCard(m[1]);
      return null;
    }
    // parser.ts 와 동일: 소유자(owner) 힌트('이은호'→'은호', '이소이'→'소이') 정규화·자동 감지
    function normalizeOwnerHint(input) {
      if (typeof input !== 'string') return null;
      var s = normText(input).replace(/\s+/g, '').toLowerCase().replace(/님$/, '');
      if (!s) return null;
      if (s === '이은호') return '은호';
      if (s === '이소이') return '소이';
      return s;
    }
    // parser.ts 와 동일: 마스킹된 이름(이*호 / 이○호 / 이O호 등) 소유자 판별
    var OWNER_IDENTITIES = [
      { key: '은호', names: ['이은호', '은호'] },
      { key: '소이', names: ['이소이', '소이'] }
    ];
    var OWNER_MASK_CHARS = '*○Ooㅇ●';
    var OWNER_MASK_RE = new RegExp('[' + OWNER_MASK_CHARS.replace(/[\]\\]/g, '\\$&') + ']');
    function maskedOwnerFromToken(token) {
      if (!OWNER_MASK_RE.test(token)) return null;
      var matchedKey = null;
      for (var oi = 0; oi < OWNER_IDENTITIES.length; oi++) {
        var owner = OWNER_IDENTITIES[oi];
        var hit = false;
        for (var ni = 0; ni < owner.names.length; ni++) {
          var name = owner.names[ni];
          if (name.length !== token.length) continue;
          var ok = true, realMatches = 0;
          for (var i = 0; i < name.length; i++) {
            var tc = token.charAt(i);
            if (OWNER_MASK_CHARS.indexOf(tc) >= 0) continue;
            if (tc !== name.charAt(i)) { ok = false; break; }
            realMatches += 1;
          }
          if (ok && realMatches >= 1) { hit = true; break; }
        }
        if (hit) {
          if (matchedKey && matchedKey !== owner.key) return null;
          matchedKey = owner.key;
        }
      }
      return matchedKey;
    }
    function detectOwnerFromText(text) {
      var src = typeof text === 'string' ? text : '';
      var plain = null, masked = null, m;
      var re = /(?:^|[^가-힣])(이은호|은호|이소이|소이)(?=\s*님|[^가-힣]|$)/g;
      while ((m = re.exec(src)) !== null) {
        plain = { key: (m[1] === '이은호' || m[1] === '은호') ? '은호' : '소이', index: m.index };
        break;
      }
      var maskRe = /(?:^|[^가-힣])([가-힣][가-힣*○Ooㅇ●]{1,3})(?=\s*님|[^가-힣]|$)/g;
      while ((m = maskRe.exec(src)) !== null) {
        var token = m[1];
        if (token.length > 2 && token.charAt(token.length - 1) === '님') token = token.slice(0, -1);
        var key = maskedOwnerFromToken(token);
        if (key) { masked = { key: key, index: m.index }; break; }
      }
      if (plain && masked) return masked.index < plain.index ? masked.key : plain.key;
      if (plain) return plain.key;
      return masked ? masked.key : null;
    }
    function resolveOwnerHint(text, explicit) {
      var fromRequest = normalizeOwnerHint(explicit);
      if (fromRequest) return fromRequest;
      return detectOwnerFromText(text);
    }
    function cardMatchesOwner(c, ownerKey) {
      if (!ownerKey) return false;
      return String(c.name || '').replace(/\s+/g, '').toLowerCase().indexOf(ownerKey) >= 0;
    }
    function matchCard(parsed, cards) {
      if (parsed.channel !== 'card' || !parsed.issuer) return { card: null, confidence: 'none' };
      var active = cards.filter(function (c) { return c && c.active !== false; });
      var pi = issuerKey(parsed.issuer);
      var pCore = parsed.issuer.replace(/\s+/g, '').replace(/페이$/, '').replace(/카드$/, '').toLowerCase();
      var sub = parsed.subCard ? normalizeSubCard(parsed.subCard) : '';
      function issuerMatches(c) {
        var raw = String(c.issuer || '').trim();
        if (raw) {
          var ci = issuerKey(raw);
          if (ci && pi && (ci === pi || pi.indexOf(ci) >= 0 || ci.indexOf(pi) >= 0)) return true;
        }
        var nm = String(c.name || '').replace(/\s+/g, '').toLowerCase();
        return pCore.length >= 2 && nm.indexOf(pCore) >= 0;
      }
      function subMatches(c) {
        if (sub.length < 2) return false;
        var nm = String(c.name || '').replace(/\s+/g, '').toLowerCase();
        var is = String(c.issuer || '').replace(/\s+/g, '').toLowerCase();
        return nm.indexOf(sub) >= 0 || is.indexOf(sub) >= 0 || normalizeSubCard(is) === sub;
      }
      var pool = [];
      if (sub.length >= 2) {
        var bySub = active.filter(subMatches);
        if (bySub.length) {
          var refined = bySub.filter(function (c) {
            var raw = String(c.issuer || '').trim();
            if (!raw) return false;
            var ci = issuerKey(raw);
            return !!ci && !!pi && (ci === pi || pi.indexOf(ci) >= 0 || ci.indexOf(pi) >= 0);
          });
          pool = refined.length ? refined : bySub;
        }
      }
      if (!pool.length) pool = active.filter(issuerMatches);
      if (!pool.length) return { card: null, confidence: 'none' };
      var ownerKeyForLast4 = normalizeOwnerHint(parsed.owner);
      if (parsed.cardLast4) {
        var last4Hits = pool.filter(function (c) { return (c.last4 || '') === parsed.cardLast4; });
        if (last4Hits.length === 1) return { card: last4Hits[0], confidence: 'high' };
        if (last4Hits.length > 1) {
          if (ownerKeyForLast4) {
            var ownHits = last4Hits.filter(function (c) { return cardMatchesOwner(c, ownerKeyForLast4); });
            if (ownHits.length === 1) return { card: ownHits[0], confidence: 'high' };
            if (ownHits.length > 1) {
              ownHits.sort(function (a, b) { return String(a.name || '').localeCompare(String(b.name || '')); });
              return { card: ownHits[0], confidence: 'high' };
            }
          }
          return { card: last4Hits[0], confidence: 'high' };
        }
      }
      if (pool.length === 1) return { card: pool[0], confidence: 'medium' };
      // 소유자 힌트(요청 owner 또는 문자 원문 자동 감지)가 있으면 localeCompare 정렬 전에
      // 카드 이름에 소유자 이름이 포함된 카드('은호네이버' / '소이네이버' 등)를 우선한다.
      if (pool.length > 1) {
        var ownerKey = normalizeOwnerHint(parsed.owner);
        if (ownerKey) {
          var byOwner = pool.filter(function (c) { return cardMatchesOwner(c, ownerKey); });
          if (byOwner.length === 1) return { card: byOwner[0], confidence: 'high' };
          if (byOwner.length > 1) pool = byOwner;
        }
      }
      var sorted = pool.slice().sort(function (a, b) { return String(a.name || '').localeCompare(String(b.name || '')); });
      return { card: sorted[0], confidence: 'medium' };
    }
    // parser.ts 와 동일: '네이버페이'는 카드 헤더(문장 시작/대괄호)일 때만 강한 카드사 신호로 본다.
    var NAVER_PAY_HEADER_RE = /(?:^\s*\[?\s*(?:네이버\s*페이|N\s*pay)|\[\s*(?:네이버\s*페이|N\s*pay)\s*\])/i;
    function issuerHeaderRe(x) { return x[0] === '네이버페이' ? NAVER_PAY_HEADER_RE : x[1]; }
    // parser.ts 와 동일: 롯데카드 제휴 카드 '엘지헬로비전' — '롯데' 없이 제휴 카드명 + 괄호 마스킹 번호만 오는 형식
    //   이*호 엘지헬로비전(7*1*)
    //   한글 '엘지헬로비전'(공백 허용)만 인식한다 — 영문 'LG헬로비전'은 제외(이은호 님 2026-12-22 요청).
    var HELLO_VISION_TOKEN_RE = /엘지\s*헬로\s*비전/;
    var HELLO_VISION_CARD_LINE_RE = /엘지\s*헬로\s*비전\s*(?:카드)?\s*\(\s*(?=[\d*]*\d)[\d*]{3,}\s*\)/;
    var HELLO_VISION_APPROVAL_RE = /승인\s*취소|승인취소|결제\s*취소|결제취소|승인|결제|취소/;
    var HELLO_VISION_SUB_CARD = '엘지헬로비전';
    function detectHelloVisionBrand(text) {
      var line = HELLO_VISION_CARD_LINE_RE.exec(text);
      if (line) return { subCard: HELLO_VISION_SUB_CARD, strong: true, index: line.index };
      var token = HELLO_VISION_TOKEN_RE.exec(text);
      if (token && HELLO_VISION_APPROVAL_RE.test(text)) return { subCard: HELLO_VISION_SUB_CARD, strong: false, index: token.index };
      return null;
    }
    function detectCardBrand(text) {
      var best = null;
      for (var i = 0; i < CARD_ISSUERS.length; i++) {
        var x = CARD_ISSUERS[i];
        var wide = x[1].exec(text);
        if (!wide) continue;
        var header = issuerHeaderRe(x).exec(text);
        var strong = !!header;
        var index = header ? header.index : wide.index;
        var better = !best || (strong && !best.strong) || (strong === best.strong && index < best.index);
        if (better) best = { rule: x, index: index, strong: strong };
      }
      var hello = detectHelloVisionBrand(text);
      if (hello) {
        if (best && best.rule[0] === '롯데') {
          return { issuer: '롯데', subCard: detectSubCard(text, best.rule[2]) || hello.subCard };
        }
        var helloBetter = !best || (hello.strong && !best.strong) || (hello.strong === best.strong && hello.index < best.index);
        if (helloBetter) return { issuer: '롯데', subCard: hello.subCard };
      }
      if (!best) return { issuer: null, subCard: null };
      return { issuer: best.rule[0], subCard: detectSubCard(text, best.rule[2]) };
    }
    function parse(text, receivedAt, rawText, ownerHint) {
      var normalized = normText(text);
      var bank = null, i;
      var brand = detectCardBrand(normalized);
      var cardIssuer = brand.issuer, subCard = brand.subCard;
      if (!cardIssuer) { for (i = 0; i < BANK_ISSUERS.length; i++) { if (BANK_ISSUERS[i][1].test(normalized)) { bank = BANK_ISSUERS[i][0]; break; } } }
      var channel = cardIssuer ? 'card' : (bank ? 'bank' : 'card');
      var issuer = cardIssuer || bank || null;
      if (cardIssuer) { /* subCard 는 카드일 때만 */ } else { subCard = null; }
      var canceled = /취소|환불/.test(normalized);
      var dt = extractDateTime(normalized, receivedAt);
      var amount = extractAmount(normalized);
      var merchant = extractMerchant(normalized);
      var last4 = channel === 'card' ? extractLast4(normalized) : null;
      var owner = resolveOwnerHint(normalized, ownerHint);
      var installment = channel === 'card' ? extractInstallment(normalized) : null;
      var kind = 'expense';
      if (channel === 'bank' && /입금|입금완료|이체\s*입금/.test(normalized)) kind = 'income';
      var reason = null;
      if (!issuer) reason = 'unknown_issuer';
      else if (amount === null || amount <= 0) reason = 'amount_not_found';
      else if (/충전/.test(normalized) && !/결제|승인/.test(normalized)) reason = 'unsupported_charge';
      return {
        channel: channel, issuer: issuer, subCard: subCard, kind: kind, amount: amount || 0, date: dt.date, time: dt.time,
        merchant: merchant, cardLast4: last4, owner: owner, installment: installment, canceled: canceled,
        rawText: rawText == null ? text : rawText, transformedText: normalized, reason: reason
      };
    }
    // parser.ts 의 matchSmsRoute 와 동일: 제외/치환 적용 뒤 가맹점·치환 원문에서 키워드 우선순위 순 매칭
    function routePriority(r) { var n = r && r.priority != null ? Number(r.priority) : NaN; return isFinite(n) ? n : 100; }
    function keywordNeedle(kw) { return String(kw == null ? '' : kw).trim().toLowerCase().replace(/\s+/g, ''); }
    function keywordMatches(parts, kw) {
      var needle = keywordNeedle(kw);
      if (!needle) return false;
      for (var i = 0; i < parts.length; i++) {
        if (String(parts[i] == null ? '' : parts[i]).toLowerCase().replace(/\s+/g, '').indexOf(needle) >= 0) return true;
      }
      return false;
    }
    function matchRoute(parsed, routes) {
      var list = (routes || []).map(function (r, i) { return { r: r, i: i }; })
        .filter(function (x) { return x.r && x.r.active !== false && x.r.is_active !== false && typeof x.r.keyword === 'string' && x.r.keyword.trim().length > 0; })
        .sort(function (a, b) { return (routePriority(a.r) - routePriority(b.r)) || (a.i - b.i); });
      for (var i = 0; i < list.length; i++) {
        var r = list[i].r;
        if (keywordMatches([parsed.merchant, parsed.transformedText], r.keyword)) {
          return { rule: r, bookId: r.bookId || r.book_id || null, bookName: r.bookName || r.book_name || null };
        }
      }
      return null;
    }
    // parser.ts 의 matchSmsCategory 와 동일: 치환 후 가맹점/제목·치환 원문에서 키워드 우선순위 순 매칭
    function matchCategory(parsed, categoryRules) {
      var list = (categoryRules || []).map(function (r, i) { return { r: r, i: i }; })
        .filter(function (x) { return x.r && x.r.active !== false && x.r.is_active !== false && typeof x.r.keyword === 'string' && x.r.keyword.trim().length > 0; })
        .sort(function (a, b) { return (routePriority(a.r) - routePriority(b.r)) || (a.i - b.i); });
      for (var i = 0; i < list.length; i++) {
        var r = list[i].r;
        if (keywordMatches([parsed.merchant, parsed.transformedText], r.keyword)) {
          return { rule: r, categoryId: r.categoryId || r.category_id || null, categoryName: r.categoryName || r.category_name || null };
        }
      }
      return null;
    }
    function processText(text, rules, cards, receivedAt, ownerHint, routes, categoryRules) {
      var warnings = [];
      var raw = typeof text === 'string' ? text : '';
      var normalizedRaw = normText(raw);
      var recv = receivedAt ? new Date(receivedAt) : new Date();
      if (isNaN(recv.getTime())) recv = new Date();
      var active = (rules || []).filter(function (r) { return r && r.active !== false && typeof r.pattern === 'string' && r.pattern.length > 0; })
        .slice().sort(function (a, b) { return (a.priority || 100) - (b.priority || 100); });
      var i;
      for (i = 0; i < active.length; i++) {
        if (active[i].ruleType === 'exclude' && ruleMatches(normalizedRaw, active[i])) {
          return { status: 'excluded', matchedRule: active[i], warnings: warnings };
        }
      }
      var transformed = normalizedRaw;
      for (i = 0; i < active.length; i++) {
        if (active[i].ruleType === 'replace' && (active[i].targetField || 'raw') === 'raw') {
          var res = applyReplace(transformed, active[i]);
          transformed = res.text;
          if (res.warning) warnings.push(res.warning);
        }
      }
      var parsed = parse(transformed, recv, raw, ownerHint);
      if (parsed.canceled) return { status: 'canceled', parsed: parsed, warnings: warnings };
      for (i = 0; i < active.length; i++) {
        if (active[i].ruleType === 'replace' && active[i].targetField === 'merchant' && parsed.merchant) {
          var res2 = applyReplace(parsed.merchant, active[i]);
          var next = res2.text.trim();
          if (next) parsed.merchant = next;
          if (res2.warning) warnings.push(res2.warning);
        }
      }
      if (parsed.reason) return { status: 'parse_failed', reason: parsed.reason, parsed: parsed, warnings: warnings };
      var matched = matchCard(parsed, cards || []);
      var routeHit = matchRoute(parsed, routes || []);
      var catHit = matchCategory(parsed, categoryRules || []);
      return {
        status: 'ok', parsed: parsed, card: matched.card, confidence: matched.confidence,
        route: routeHit ? routeHit.rule : null, routeBookId: routeHit ? routeHit.bookId : null, routeBookName: routeHit ? routeHit.bookName : null,
        category: catHit ? catHit.rule : null, categoryId: catHit ? catHit.categoryId : null, categoryName: catHit ? catHit.categoryName : null,
        warnings: warnings
      };
    }
    return { processText: processText, sha256Hex: sha256Hex, matchRoute: matchRoute, matchCategory: matchCategory };
  })();

  // SHA-256 (parser.ts 의 순수 JS 구현과 동일) — Excel ingest_hash 계산용
  var SHA256_K = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2
  ];
  function rotr32(x, n) { return ((x >>> n) | (x << (32 - n))) >>> 0; }
  function utf8Bytes(str) {
    var bytes = [];
    for (var i = 0; i < str.length; i++) {
      var code = str.charCodeAt(i);
      if (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) {
        var next = str.charCodeAt(i + 1);
        if (next >= 0xdc00 && next <= 0xdfff) { code = ((code - 0xd800) << 10) + (next - 0xdc00) + 0x10000; i++; }
      }
      if (code < 0x80) bytes.push(code);
      else if (code < 0x800) bytes.push(0xc0 | (code >> 6), 0x80 | (code & 0x3f));
      else if (code < 0x10000) bytes.push(0xe0 | (code >> 12), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
      else bytes.push(0xf0 | (code >> 18), 0x80 | ((code >> 12) & 0x3f), 0x80 | ((code >> 6) & 0x3f), 0x80 | (code & 0x3f));
    }
    return bytes;
  }
  function sha256Hex(input) {
    var msg = utf8Bytes(String(input));
    var bitLen = msg.length * 8;
    msg.push(0x80);
    while (msg.length % 64 !== 56) msg.push(0);
    var hi = Math.floor(bitLen / 0x100000000);
    var lo = bitLen >>> 0;
    msg.push((hi >>> 24) & 0xff, (hi >>> 16) & 0xff, (hi >>> 8) & 0xff, hi & 0xff);
    msg.push((lo >>> 24) & 0xff, (lo >>> 16) & 0xff, (lo >>> 8) & 0xff, lo & 0xff);
    var H = [0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19];
    var w = new Array(64);
    for (var off = 0; off < msg.length; off += 64) {
      for (var i = 0; i < 16; i++) {
        w[i] = ((msg[off + i * 4] << 24) | (msg[off + i * 4 + 1] << 16) | (msg[off + i * 4 + 2] << 8) | msg[off + i * 4 + 3]) >>> 0;
      }
      for (var i2 = 16; i2 < 64; i2++) {
        var s0 = (rotr32(w[i2 - 15], 7) ^ rotr32(w[i2 - 15], 18) ^ (w[i2 - 15] >>> 3)) >>> 0;
        var s1 = (rotr32(w[i2 - 2], 17) ^ rotr32(w[i2 - 2], 19) ^ (w[i2 - 2] >>> 10)) >>> 0;
        w[i2] = (w[i2 - 16] + s0 + w[i2 - 7] + s1) >>> 0;
      }
      var a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], f = H[5], g = H[6], h = H[7];
      for (var i3 = 0; i3 < 64; i3++) {
        var S1 = (rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25)) >>> 0;
        var ch = ((e & f) ^ (~e & g)) >>> 0;
        var temp1 = (h + S1 + ch + SHA256_K[i3] + w[i3]) >>> 0;
        var S0 = (rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22)) >>> 0;
        var maj = ((a & b) ^ (a & c) ^ (b & c)) >>> 0;
        var temp2 = (S0 + maj) >>> 0;
        h = g; g = f; f = e; e = (d + temp1) >>> 0;
        d = c; c = b; b = a; a = (temp1 + temp2) >>> 0;
      }
      H[0] = (H[0] + a) >>> 0; H[1] = (H[1] + b) >>> 0; H[2] = (H[2] + c) >>> 0; H[3] = (H[3] + d) >>> 0;
      H[4] = (H[4] + e) >>> 0; H[5] = (H[5] + f) >>> 0; H[6] = (H[6] + g) >>> 0; H[7] = (H[7] + h) >>> 0;
    }
    var out = '';
    for (var k = 0; k < 8; k++) out += ('00000000' + (H[k] >>> 0).toString(16)).slice(-8);
    return out;
  }

  function smsTestRender() {
    var input = byId('smsTestInput');
    var out = byId('smsTestResult');
    if (!out) return;
    var text = input ? input.value : '';
    if (!text.trim()) { out.innerHTML = '<div class="alert warn">문자 원문을 입력해 주세요.</div>'; return; }
    var ownerInput = byId('smsTestOwner');
    // 자동 이동 규칙은 활성 가계부를 가리키는 것만 사용(존재하지 않는 가계부 규칙은 Edge Function 과 동일하게 건너뜀)
    var activeBookIds = {};
    store.books.forEach(function (b) { if (b.active !== false) activeBookIds[b.id] = true; });
    var testRoutes = smsRoutes().map(function (r) {
      var bid = smsRouteBookIdOf(r);
      if (!bid) {
        var bn = String(r.bookName || r.book_name || '').trim();
        var hit = bn ? store.books.filter(function (b) { return b.name === bn || displayBookName(b) === bn || normKey(displayBookName(b)) === normKey(bn); })[0] : null;
        if (hit) bid = hit.id;
      }
      return bid && activeBookIds[bid] ? { id: r.id, keyword: smsRouteKeywordOf(r), bookId: bid, priority: smsRoutePriorityOf(r), active: r.active !== false && r.is_active !== false } : null;
    }).filter(Boolean);
    // 자동 분류 규칙도 활성 분류를 가리키는 것만 사용(Edge Function extractCategoryRules 와 동일)
    var activeCatIds = {};
    store.categories.forEach(function (c) { if (c && c.id && c.active !== false) activeCatIds[c.id] = true; });
    var testCategoryRules = sortedSmsCategoryRules().map(function (r) {
      var cid = smsCategoryIdOf(r);
      if (!cid) {
        var cn = String(r.categoryName || r.category_name || '').trim();
        var hitCat = cn ? store.categories.filter(function (c) { return (c.parent + ' · ' + c.name) === cn || c.name === cn; })[0] : null;
        if (hitCat) cid = hitCat.id;
      }
      return cid && activeCatIds[cid]
        ? { id: r.id, keyword: smsCategoryKeywordOf(r), categoryId: cid, categoryName: smsCategoryLabel(r), priority: smsCategoryPriorityOf(r), active: r.active !== false && r.is_active !== false }
        : null;
    }).filter(Boolean);
    var res = SmsJs.processText(text, store.smsRules, store.cards, new Date(), ownerInput ? ownerInput.value : '', testRoutes, testCategoryRules);
    var h = '';
    if (res.status === 'excluded') {
      h += '<div class="alert warn">🚫 제외 규칙에 걸렸습니다: <b>' + esc(res.matchedRule.name || res.matchedRule.pattern) + '</b> (“' + esc(res.matchedRule.pattern) + '”) → 가계부에 기록하지 않음</div>';
    } else if (res.status === 'canceled') {
      h += '<div class="alert warn">↩️ 취소/환불 문자 → 자동 반영하지 않음 (ledger_ingest_logs 에 canceled 기록)</div>';
    } else if (res.status === 'parse_failed') {
      var reasonLabel = res.reason === 'unknown_issuer' ? '카드사/은행을 인식하지 못함' : res.reason === 'amount_not_found' ? '금액을 찾지 못함' : res.reason === 'unsupported_charge' ? '충전 문자는 미지원' : res.reason;
      h += '<div class="alert err">⚠️ 파싱 실패: ' + esc(reasonLabel) + ' <span class="muted">(' + esc(res.reason) + ')</span></div>';
    } else {
      var p = res.parsed;
      var card = res.card;
      var routeHit = res.route || null;
      var routeTargetId = routeHit ? (res.routeBookId || smsRouteBookIdOf(routeHit)) : '';
      var routeBook = routeTargetId ? store.books.filter(function (b) { return b.id === routeTargetId; })[0] : null;
      var catHit = res.category || null;
      var catRuleLabel = catHit ? smsCategoryLabel(catHit) : '';
      var defaultBookObj = store.books.filter(function (b) { return b.isDefault; })[0] || store.books[0];
      var bookLine;
      if (routeHit) bookLine = esc(routeBook ? displayBookName(routeBook) : smsRouteBookName(routeHit)) + ' (자동 이동 규칙: “' + esc(routeHit.keyword) + '” 일치)';
      else if (card && card.defaultBookId) bookLine = esc(bookName(card.defaultBookId)) + ' (카드 기본 가계부)';
      else bookLine = esc(defaultBookObj ? displayBookName(defaultBookObj) : bookName(ui.bookId)) + ' (기본 가계부)';
      h += '<div class="alert ok">✅ 인식 성공 — ' + esc(p.issuer) + (p.subCard ? ' ' + esc(p.subCard) : '') + ' · ' + esc(KIND_LABEL[p.kind]) + ' · ' + fmtWon(p.amount) + '</div>' +
        '<div class="card flat mt8"><div class="kv"><span class="k">일시</span><span class="v">' + esc(p.date + (p.time ? ' ' + p.time : '')) + '</span></div>' +
        '<div class="kv"><span class="k">구분</span><span class="v">' + esc(KIND_LABEL[p.kind]) + ' (' + esc(p.channel === 'bank' ? '은행' : '카드') + ')</span></div>' +
        '<div class="kv"><span class="k">제휴/서브 카드</span><span class="v">' + esc(p.subCard || '-') + '</span></div>' +
        '<div class="kv"><span class="k">소유자 힌트</span><span class="v">' + esc(p.owner || '-') + '</span></div>' +
        '<div class="kv"><span class="k">금액</span><span class="v">' + fmtWon(p.amount) + '</span></div>' +
        '<div class="kv"><span class="k">가맹점</span><span class="v">' + esc(p.merchant || '-') + '</span></div>' +
        '<div class="kv"><span class="k">할부</span><span class="v">' + esc(p.installment || '-') + '</span></div>' +
        '<div class="kv"><span class="k">카드 끝4자리</span><span class="v">' + esc(p.cardLast4 || '-') + '</span></div>' +
        '<div class="kv"><span class="k">매칭 카드</span><span class="v">' + (card ? esc(card.name) + ' (' + esc(res.confidence) + ')' : '매칭 없음 — 카드 없이 저장') + '</span></div>' +
        '<div class="kv"><span class="k">즉시결제 정산</span><span class="v">' + (card && card.instant ? '미정산(unsettled)으로 저장 → 정산판에 표시' : '해당 없음') + '</span></div>' +
        '<div class="kv sms-test-category"><span class="k">자동 분류</span><span class="v">' + (catHit ? '“' + esc(catHit.keyword) + '” → ' + esc(catRuleLabel) : '매칭 없음') + '</span></div>' +
        '<div class="kv sms-test-route"><span class="k">자동 이동 규칙</span><span class="v">' + (routeHit ? '“' + esc(routeHit.keyword) + '” → ' + esc(routeBook ? displayBookName(routeBook) : smsRouteBookName(routeHit)) : '매칭 없음') + '</span></div>' +
        '<div class="kv sms-test-book"><span class="k">귀속 가계부</span><span class="v">' + bookLine + '</span></div>' +
        '<div class="kv"><span class="k">치환 후 원문</span><span class="v" style="font-weight:500">' + esc(p.transformedText) + '</span></div>' +
        '</div>';
      if (res.warnings && res.warnings.length) h += '<div class="alert warn mt8">' + res.warnings.map(esc).join('<br>') + '</div>';
    }
    out.innerHTML = h;
  }

  // ===========================================================================
  // 21. Excel 백업 내보내기 / 가져오기 (SheetJS)
  // ===========================================================================
  var KIND_TO_KO = { expense: '지출', income: '수입', transfer: '저축' };
  var SETTLE_TO_KO = { none: '', unsettled: '미정산', settled: '정산 완료' };
  var SOURCE_TO_KO = { manual: '수동', sms: '문자', excel_import: '엑셀', recurring: '고정' };

  function exportBackup() {
    if (typeof XLSX === 'undefined') { toast('SheetJS 를 불러오지 못했습니다', 'err'); return; }
    try {
      var wb = XLSX.utils.book_new();
      function addSheet(name, aoa) {
        var ws = XLSX.utils.aoa_to_sheet(aoa);
        XLSX.utils.book_append_sheet(wb, ws, name);
      }
      var s = store.settings;
      addSheet('설정', [['항목', '값'], ['householdName', s.householdName], ['monthStartDay', s.monthStartDay], ['weekStartDow', s.weekStartDow], ['currency', s.currency], ['exportedAt', new Date().toISOString()]]);
      addSheet('가계부', [['id', '이름', '설명', '색상', '기본', '정렬']].concat(store.books.map(function (b) { return [b.id, displayBookName(b), b.description || '', b.color, b.isDefault ? 'Y' : '', b.sortOrder]; })));
      addSheet('분류', [['id', '대분류', '소분류', '구분', '저축·종신보험', '가계부', '정렬']].concat(store.categories.map(function (c) {
        return [c.id, c.parent, c.name, c.kind, c.savings ? 'Y' : '', c.bookId ? bookName(c.bookId) : '공통', c.sortOrder];
      })));
      addSheet('자산', [['id', '이름', '종류', '기관', '계좌', '초기잔액', '메모']].concat(store.assets.map(function (a) {
        return [a.id, a.name, a.type, a.institution || '', a.accountMasked || '', a.initialBalance, a.memo || ''];
      })));
      addSheet('카드', [['id', '이름', '발급사', '종류', '끝4자리', '기본가계부', '월실적목표', '실적시작일', '결제일', '즉시결제', '정산계좌', '정산일', '색상', '메모']].concat(store.cards.map(function (c) {
        var sa = c.settlementAssetId ? assetById(c.settlementAssetId) : null;
        return [c.id, c.name, c.issuer || '', c.type, c.last4 || '', c.defaultBookId ? bookName(c.defaultBookId) : '', c.monthlyTarget || 0, c.perfStartDay || 1, c.paymentDay || '', c.instant ? 'Y' : '', sa ? sa.name : '', c.settlementDay || '', c.color || '', c.memo || ''];
      })));
      addSheet('거래내역', [
        ['id', '가계부', '날짜', '시간', '구분', '금액', '대분류', '소분류', '자산', '카드', '가맹점', '태그', '메모', '즉시결제', '정산상태', '정산일', '출처', 'ingest_hash', '원문문자', '가져오기배치ID']
      ].concat(store.transactions.map(function (t) {
        var c = catById(t.categoryId);
        var a = t.assetId ? assetById(t.assetId) : null;
        var ca = t.cardId ? cardById(t.cardId) : null;
        return [t.id, bookName(t.bookId), t.date, t.time || '', KIND_TO_KO[t.kind] || t.kind, t.amount, c ? c.parent : '', c ? c.name : '', a ? a.name : '', ca ? ca.name : '', t.merchant || '', (t.tags || []).join(','), t.memo || '', t.instant ? 'Y' : '', SETTLE_TO_KO[t.settlementStatus] || '', t.settledDate || '', SOURCE_TO_KO[t.source] || t.source || '', t.ingestHash || '', t.rawSms || '', t.importBatchId || ''];
      })));
      addSheet('예산', [['가계부', '월', '분류', '금액']].concat(store.budgets.map(function (b) {
        var c = b.categoryId ? catById(b.categoryId) : null;
        return [bookName(b.bookId), b.month, c ? (c.parent + '/' + c.name) : '총예산', b.amount];
      })));
      addSheet('고정금액', [['가계부', '이름', '구분', '금액', '분류', '자산', '카드', '매월일', '활성', '태그', '메모']].concat(store.recurring.map(function (r) {
        var c = r.categoryId ? catById(r.categoryId) : null;
        var a = r.assetId ? assetById(r.assetId) : null;
        var ca = r.cardId ? cardById(r.cardId) : null;
        return [bookName(r.bookId), r.name, KIND_TO_KO[r.kind] || r.kind, r.amount, c ? (c.parent + '/' + c.name) : '', a ? a.name : '', ca ? ca.name : '', r.dayOfMonth, r.active === false ? 'N' : 'Y', (r.tags || []).join(','), r.memo || ''];
      })));
      addSheet('문자규칙', [['이름', '유형', '매치', '패턴', '치환값', '대상', '우선순위', '활성', '비고']].concat(store.smsRules.map(function (r) {
        return [r.name || '', r.ruleType, r.matchMode, r.pattern, r.replacement || '', r.targetField || 'raw', r.priority || 100, r.active === false ? 'N' : 'Y', r.note || ''];
      })));
      addSheet('할일', [['제목', '마감일', '우선순위', '완료', '가계부', '태그', '메모']].concat(store.todos.map(function (t) { return [t.title, t.dueDate || '', t.priority, t.done ? 'Y' : 'N', t.bookId ? bookName(t.bookId) : '', (t.tags || []).join(','), t.memo || '']; })));
      addSheet('메모', [['제목', '내용', '고정', '가계부', '태그']].concat(store.memos.map(function (m) { return [m.title || '', m.body || '', m.pinned ? 'Y' : 'N', m.bookId ? bookName(m.bookId) : '', (m.tags || []).join(',')]; })));

      var fname = 'couple-ledger-backup-' + todayYMD() + '.xlsx';
      XLSX.writeFile(wb, fname);
      toast('Excel 백업 파일을 내려받았습니다: ' + fname, 'ok');
    } catch (err) {
      toast('Excel 내보내기 실패: ' + (err && err.message ? err.message : err), 'err');
    }
  }

  function exportTemplate() {
    if (typeof XLSX === 'undefined') { toast('SheetJS 를 불러오지 못했습니다', 'err'); return; }
    try {
      var wb = XLSX.utils.book_new();
      var today = todayYMD();
      var ws = XLSX.utils.aoa_to_sheet([
        ['가계부', '날짜', '시간', '구분', '금액', '대분류', '소분류', '자산', '카드', '가맹점', '태그', '메모'],
        ['소은가게부', today, '12:30', '지출', 12000, '식비', '외식', '생활비 통장', '', '김밥천국', '점심', '샘플 행'],
        ['소은가게부', today, '09:00', '수입', 3200000, '수입', '급여', '소이 계좌', '', '급여 (소이)', '급여', '샘플 행'],
        ['은호', today, '14:20', '지출', 5600, '식비', '카페·간식', '', '은호네이버', '스타벅스', '카페', '즉시결제 카드는 카드 이름으로 자동 매칭']
      ]);
      XLSX.utils.book_append_sheet(wb, ws, '거래내역');
      XLSX.writeFile(wb, 'couple-ledger-import-template.xlsx');
      toast('가져오기 양식(샘플)을 내려받았습니다', 'ok');
    } catch (err) {
      toast('양식 생성 실패: ' + (err && err.message ? err.message : err), 'err');
    }
  }

  var IMPORT_CANDIDATES = {
    date: ['날짜', '일자', '거래일', '거래일자', '사용일', '사용일자', 'date', '결제일', '거래날짜'],
    time: ['시간', '시각', '거래시간', 'time'],
    kind: ['구분', '유형', '타입', '수입지출', '수지', 'kind', 'type', '거래구분'],
    amount: ['금액', '사용금액', '결제금액', '출금', 'amount', '합계', '거래금액'],
    parent: ['대분류', '분류1', '카테고리대', '분류대', '상위분류'],
    child: ['소분류', '분류2', '카테고리소', '분류소', '하위분류'],
    category: ['분류', '카테고리', 'category'],
    asset: ['자산', '계좌', '결제계좌', 'asset', 'account', '출금계좌', '입금계좌'],
    card: ['카드', '카드명', '카드사', 'card'],
    payment: ['결제수단'],
    book: ['가계부', '장부', 'book'],
    merchant: ['가맹점', '사용처', '상호', '거래처', '내역', '품목', 'merchant', 'description', '내용'],
    memo: ['메모', '비고', 'memo', 'note'],
    tags: ['태그', 'tags']
  };
  function normHeader(s) { return String(s == null ? '' : s).toLowerCase().replace(/\s+/g, '').replace(/[·・_\-()/\[\]]/g, ''); }

  function detectImportMapping(headerRow) {
    var normed = (headerRow || []).map(normHeader);
    var mapping = {};
    var used = {};
    Object.keys(IMPORT_CANDIDATES).forEach(function (field) {
      var cands = IMPORT_CANDIDATES[field];
      var found = -1;
      // 1차: 정확 일치
      for (var c = 0; c < cands.length && found < 0; c++) {
        var ck = normHeader(cands[c]);
        for (var i = 0; i < normed.length; i++) {
          if (!used[i] && normed[i] === ck) { found = i; break; }
        }
      }
      // 2차: 부분 일치 (대분류/소분류 같은 충돌을 피하려 정확 일치가 없을 때만)
      if (found < 0 && ['date', 'kind', 'amount', 'merchant', 'memo', 'book', 'tags', 'category', 'asset', 'card', 'payment', 'time'].indexOf(field) >= 0) {
        for (var c2 = 0; c2 < cands.length && found < 0; c2++) {
          var ck2 = normHeader(cands[c2]);
          if (ck2.length < 2) continue;
          for (var i2 = 0; i2 < normed.length; i2++) {
            if (!used[i2] && normed[i2].indexOf(ck2) >= 0) { found = i2; break; }
          }
        }
      }
      if (found >= 0) { mapping[field] = found; used[found] = true; }
    });
    return mapping;
  }

  // 실제 함쓰가계부 Excel 백업: 단일 시트 '함쓰가계부', A~T 20개 컬럼
  var HANSSEU_COLUMNS = {
    date: ['날짜'], kind: ['구분'], baseCurrency: ['기본통화'], amount: ['기본통화금액'], merchant: ['내용'],
    parent: ['분류그룹'], child: ['분류'], tags: ['태그'], subCurrency: ['보조통화'], subRate: ['보조통화환율'], subAmount: ['보조통화금액'],
    outAssetType: ['출금자산유형'], outAsset: ['출금자산'], inAssetType: ['입금자산유형'], inAsset: ['입금자산'],
    installmentFlag: ['할부여부'], installmentMonths: ['할부개월'], installmentTotalMonths: ['할부총개월'], memo: ['메모'], registrant: ['등록자']
  };
  function isHansseuHeader(headerRow) {
    var set = {};
    (headerRow || []).forEach(function (h) { set[normHeader(h)] = true; });
    return !!(set[normHeader('기본통화금액')] && set[normHeader('분류그룹')] && set[normHeader('출금자산')] && set[normHeader('입금자산')]);
  }
  function detectHansseuMapping(headerRow) {
    var idx = {};
    (headerRow || []).forEach(function (h, i) {
      var k = normHeader(h);
      if (k && idx[k] == null) idx[k] = i;
    });
    var mapping = {};
    Object.keys(HANSSEU_COLUMNS).forEach(function (field) {
      var names = HANSSEU_COLUMNS[field];
      for (var i = 0; i < names.length; i++) {
        var at = idx[normHeader(names[i])];
        if (at != null) { mapping[field] = at; break; }
      }
    });
    return mapping;
  }

  function parseKindCell(v) {
    var s = String(v == null ? '' : v).toLowerCase().replace(/\s+/g, '');
    if (!s) return null;
    var transfer = ['저축', '이체', '이동', '송금', 'transfer']; // '이체'는 기존 엑셀 백업 호환용
    
    var income = ['수입', '입금', '받음', '급여', 'income'];
    var expense = ['지출', '출금', '사용', '결제', '카드', '현금', '변동지출', '고정지출', 'spent', 'expense', 'out'];
    var i;
    for (i = 0; i < transfer.length; i++) if (s.indexOf(transfer[i]) >= 0) return 'transfer';
    for (i = 0; i < income.length; i++) if (s.indexOf(income[i]) >= 0) return 'income';
    for (i = 0; i < expense.length; i++) if (s.indexOf(expense[i]) >= 0) return 'expense';
    return null;
  }
  function parseAmountCell(v) {
    if (typeof v === 'number' && isFinite(v)) return Math.round(Math.abs(v));
    var n = Number(String(v == null ? '' : v).replace(/[^\d.\-]/g, ''));
    if (!isFinite(n) || n === 0) return null;
    return Math.round(Math.abs(n));
  }
  function parseBoolCell(v) {
    if (v === true || v === 1) return true;
    if (v === false || v === 0 || v == null || v === '') return false;
    var s = String(v).trim().toLowerCase();
    return s === '1' || s === 'true' || s === 't' || s === 'y' || s === 'yes' || s === '예' || s === '할부' || s === 'o';
  }
  function parseIntCell(v) {
    if (v == null || v === '') return null;
    if (typeof v === 'number' && isFinite(v)) return Math.round(v);
    var m = String(v).match(/\d+/);
    if (!m) return null;
    var n = Number(m[0]);
    return isFinite(n) ? n : null;
  }
  function parseDecimalCell(v) {
    if (v == null || v === '') return null;
    if (typeof v === 'number' && isFinite(v)) return v;
    var n = Number(String(v).replace(/[^\d.\-]/g, ''));
    return isFinite(n) ? n : null;
  }
  function splitTagsCommaOnly(s) {
    // 함쓰가계부 '태그' 컬럼: 쉼표(,) 구분만 사용. 값 안의 '#'/'/'는 태그 일부로 보존.
    var out = [];
    String(s == null ? '' : s).split(',').forEach(function (x) {
      var t = x.trim();
      if (t && out.indexOf(t) < 0) out.push(t);
    });
    return out;
  }
  function parseTimeCell(v) {
    if (v == null || v === '') return null;
    if (v instanceof Date) return pad2(v.getHours()) + ':' + pad2(v.getMinutes());
    if (typeof v === 'number' && isFinite(v)) {
      var frac = v - Math.floor(v);
      var mins = Math.round(frac * 1440) % 1440;
      return pad2(Math.floor(mins / 60)) + ':' + pad2(mins % 60);
    }
    var m = String(v).match(/(\d{1,2}):(\d{2})/);
    if (m) return pad2(Number(m[1])) + ':' + pad2(Number(m[2]));
    return null;
  }
  function parseDateCell(v) {
    if (v == null || v === '') return null;
    if (v instanceof Date && !isNaN(v.getTime())) {
      var hv = v.getHours(), mv = v.getMinutes();
      return { date: v.getFullYear() + '-' + pad2(v.getMonth() + 1) + '-' + pad2(v.getDate()), time: (hv || mv) ? pad2(hv) + ':' + pad2(mv) : null };
    }
    if (typeof v === 'number' && isFinite(v) && v > 20000 && v < 80000) {
      // Excel 시리얼 날짜 (1900 체계)
      if (typeof XLSX !== 'undefined' && XLSX.SSF && XLSX.SSF.parse_date_code) {
        var p = XLSX.SSF.parse_date_code(v);
        if (p && p.y) return { date: p.y + '-' + pad2(p.m) + '-' + pad2(p.d), time: (p.H || p.M) ? pad2(p.H || 0) + ':' + pad2(p.M || 0) : null };
      }
      var d = new Date(Date.UTC(1899, 11, 30) + Math.round(v * 86400000));
      return { date: d.getUTCFullYear() + '-' + pad2(d.getUTCMonth() + 1) + '-' + pad2(d.getUTCDate()), time: null };
    }
    var s = String(v).trim();
    // 함쓰가계부: 문자열 YYYYMMDD 8자리 (예: '20240305')
    var m8 = s.match(/^(\d{4})(\d{2})(\d{2})$/);
    if (m8) {
      var mo8 = Number(m8[2]), dd8 = Number(m8[3]);
      if (mo8 < 1 || mo8 > 12 || dd8 < 1 || dd8 > 31) return null;
      return { date: m8[1] + '-' + pad2(mo8) + '-' + pad2(dd8), time: null };
    }
    var m = s.match(/(\d{4})\s*[.\-\/년]\s*(\d{1,2})\s*[.\-\/월]\s*(\d{1,2})\s*일?(?:[ T]+(\d{1,2}):(\d{2}))?/);
    if (m) {
      var mo = Number(m[2]), dd = Number(m[3]);
      if (mo < 1 || mo > 12 || dd < 1 || dd > 31) return null;
      return { date: m[1] + '-' + pad2(mo) + '-' + pad2(dd), time: m[4] ? pad2(Number(m[4])) + ':' + pad2(Number(m[5])) : null };
    }
    return null;
  }
  function inferSavings(parent, name) {
    return /저축|적금|청약|연금|종신/.test(String(parent || '') + ' ' + String(name || ''));
  }
  function findCategoryByNames(parent, name) {
    var pK = normKey(parent), nK = normKey(name);
    var exact = store.categories.filter(function (c) { return normKey(c.parent) === pK && normKey(c.name) === nK; })[0];
    if (exact) return exact;
    if (!pK) {
      var byName = store.categories.filter(function (c) { return normKey(c.name) === nK; });
      if (byName.length === 1) return byName[0];
    }
    return null;
  }
  function findAssetByName(name) {
    var k = normKey(name);
    if (!k) return null;
    return store.assets.filter(function (a) { return normKey(a.name) === k; })[0] || null;
  }
  function findCardByName(name) {
    var k = normKey(name);
    if (!k) return null;
    var byName = store.cards.filter(function (c) { return normKey(c.name) === k; })[0];
    if (byName) return byName;
    var byIssuer = store.cards.filter(function (c) { return normKey(c.issuer) === k || normKey(c.name).indexOf(k) >= 0; });
    return byIssuer.length === 1 ? byIssuer[0] : null;
  }

  function openImportModal() {
    var h = '<div class="modal-backdrop" data-action="modal-close"><div class="modal wide" role="dialog" aria-modal="true">' +
      modalHead('Excel 복원 / 가져오기') +
      '<div class="stack">' +
        '<div class="field"><label for="importFile">Excel 파일 선택 (.xlsx / .xls / .csv)</label><input type="file" id="importFile" class="input" accept=".xlsx,.xls,.csv"></div>' +
        '<div class="form-grid two">' +
          '<div class="field"><label for="impDefaultBook">기본 가계부 (파일에 가계부 값이 없거나 모를 때)</label><select class="select" id="impDefaultBook">' + bookOptionsHtml(resolveRealBookId(ui.bookId)) + '</select></div>' +
          '<div class="field"><label>옵션</label><div class="stack" style="gap:4px">' +
            '<label class="row small" style="cursor:pointer"><input type="checkbox" id="impAutoCreate" checked> 미등록 분류·자산·카드 자동 생성</label>' +
            '<label class="row small" style="cursor:pointer"><input type="checkbox" id="impKeepDup"> 파일 내 완전 중복도 모두 반영(기본: 건너뜀)</label>' +
          '</div></div>' +
        '</div>' +
        '<div id="impPreviewArea"><div class="alert info">파일을 선택하면 컬럼을 자동으로 매핑하고, 중복·오류를 검사한 미리보기를 보여줍니다. (파일은 브라우저 안에서만 처리됩니다)</div></div>' +
      '</div>' +
      '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">닫기</button><button type="button" class="btn primary" id="impApplyBtn" data-action="import-apply" disabled>일괄 반영</button></div>' +
    '</div></div>';
    importPreview = null;
    openModal(h);
    var fileEl = byId('importFile');
    if (fileEl) fileEl.addEventListener('change', function () {
      var f = fileEl.files && fileEl.files[0];
      if (f) handleImportFile(f);
    });
  }

  function handleImportFile(file) {
    if (typeof XLSX === 'undefined') { toast('SheetJS 를 불러오지 못했습니다', 'err'); return; }
    var area = byId('impPreviewArea');
    if (area) area.innerHTML = '<div class="alert info">📄 ' + esc(file.name) + ' 읽는 중…</div>';
    var reader = new FileReader();
    reader.onerror = function () { if (area) area.innerHTML = '<div class="alert err">파일을 읽지 못했습니다.</div>'; };
    reader.onload = function (ev) {
      try {
        var data = new Uint8Array(ev.target.result);
        var wb = XLSX.read(data, { type: 'array', cellDates: true });
        if (!wb.SheetNames || !wb.SheetNames.length) throw new Error('시트가 없는 파일입니다');
        // 시트 선택: 자체 백업 '거래내역' → 실제 함쓰 '함쓰가계부' → 첫 시트
        var sheetName = wb.SheetNames[0];
        var preferredSheets = ['거래내역', '함쓰가계부'];
        for (var ps = 0; ps < preferredSheets.length; ps++) {
          if (wb.SheetNames.indexOf(preferredSheets[ps]) >= 0) { sheetName = preferredSheets[ps]; break; }
        }
        var ws = wb.Sheets[sheetName];
        var rows = XLSX.utils.sheet_to_json(ws, { header: 1, raw: true, defval: '', blankrows: false });
        if (!rows.length) throw new Error('시트가 비어 있습니다');

        // 헤더 행 찾기: 상위 10행 중 매핑되는 열이 가장 많은 행
        var bestRow = 0, bestMap = null, bestCount = 0, bestFormat = 'generic';
        for (var r = 0; r < Math.min(10, rows.length); r++) {
          var hs = isHansseuHeader(rows[r]);
          var mp = hs ? detectHansseuMapping(rows[r]) : detectImportMapping(rows[r]);
          var cnt = Object.keys(mp).length;
          if (cnt > bestCount) { bestCount = cnt; bestRow = r; bestMap = mp; bestFormat = hs ? 'hansseu' : 'generic'; }
        }
        if (bestCount < 2) {
          if (area) area.innerHTML = '<div class="alert err">헤더 행을 찾지 못했어요. 첫 행에 날짜·구분·금액 같은 열 이름이 있어야 합니다.</div>';
          return;
        }
        var headers = rows[bestRow].map(function (h) { return String(h == null ? '' : h).trim(); });
        var format = bestFormat;
        if (format !== 'hansseu' && headers.indexOf('가계부') >= 0 && headers.indexOf('날짜') >= 0 && headers.indexOf('금액') >= 0 && headers.indexOf('id') >= 0) format = 'backup';

        importPreview = {
          fileName: file.name, sheetName: sheetName, format: format, headers: headers, mapping: bestMap, headerRow: bestRow,
          dataRows: rows.slice(bestRow + 1), rows: [], options: { autoCreate: true, keepDuplicatesInFile: false }
        };
        parseImportRows();
        reclassifyImport();
        renderImportPreview();
      } catch (err) {
        if (area) area.innerHTML = '<div class="alert err">파일 처리 실패: ' + esc(err && err.message ? err.message : err) + '</div>';
      }
    };
    reader.readAsArrayBuffer(file);
  }

  function parseImportRows() {
    var p = importPreview;
    var m = p.mapping;
    var rows = [];
    p.dataRows.forEach(function (rawRow, idx) {
      if (!rawRow || !rawRow.length) return;
      var nonEmpty = rawRow.some(function (c) { return c !== '' && c != null; });
      if (!nonEmpty) return;
      function cell(field) { return m[field] != null ? rawRow[m[field]] : ''; }
      var row = { rowNo: p.headerRow + 2 + idx, baseError: null };
      // 날짜/시간
      var dateCell = cell('date');
      var dt = parseDateCell(dateCell);
      var timeCell = cell('time');
      var tTime = parseTimeCell(timeCell);
      if (dt) { row.date = dt.date; row.time = tTime || dt.time || null; }
      else { row.date = ''; row.time = null; row.baseError = '날짜 형식 오류'; }
      // 시간 셀이 문자열에 포함 안 된 경우 재시도
      if (row.date && !row.time && timeCell !== '' && timeCell != null) {
        var tt = parseTimeCell(timeCell); if (tt) row.time = tt;
      }
      // 구분
      var kindRaw = cell('kind');
      row.kind = parseKindCell(kindRaw);
      // 구분 셀이 비어 있으면 음수 금액 → 지출로 추정
      if (!row.kind && (kindRaw === '' || kindRaw == null) && typeof cell('amount') === 'number' && cell('amount') < 0) row.kind = 'expense';
      if (!row.kind && !row.baseError) row.baseError = '구분을 알 수 없음';
      // 금액
      row.amount = parseAmountCell(cell('amount'));
      if (!row.amount && !row.baseError) row.baseError = '금액 없음/0';
      // 분류
      var parent = String(cell('parent') || '').trim();
      var child = String(cell('child') || '').trim();
      var catRaw = String(cell('category') || '').trim();
      if (!parent && !child && catRaw) {
        if (/[\/>›]/.test(catRaw)) {
          var parts = catRaw.split(/\s*[\/>›]\s*/);
          parent = parts[0]; child = parts.slice(1).join(' ').trim();
        } else {
          child = catRaw;
        }
      }
      if (parent && !child) child = parent;
      if (!parent && child) parent = '미분류';
      row.catParent = parent; row.catName = child;
      // 자산 / 카드 / 결제수단
      var assetName = '', cardName = '', toAssetName = '';
      if (p.format === 'hansseu') {
        // 실제 함쓰가계부: 출금자산/입금자산(+유형). 유형에 '카드'가 있거나 카드 목록에 있으면 카드로 본다.
        var outType = String(cell('outAssetType') || '').trim();
        var outName = String(cell('outAsset') || '').trim();
        var inType = String(cell('inAssetType') || '').trim();
        var inName = String(cell('inAsset') || '').trim();
        var looksCard = function (typeStr, nameStr) {
          if (/카드|card|credit|debit|체크|신용/i.test(typeStr)) return true;
          if (!typeStr && nameStr && findCardByName(nameStr)) return true;
          return false;
        };
        if (row.kind === 'income') {
          if (inName) { if (looksCard(inType, inName)) cardName = inName; else assetName = inName; }
        } else if (row.kind === 'transfer') {
          if (outName) { if (looksCard(outType, outName)) cardName = outName; else assetName = outName; }
          if (inName) toAssetName = inName;
        } else {
          if (outName) { if (looksCard(outType, outName)) cardName = outName; else assetName = outName; }
        }
        row.assetType = row.kind === 'income' ? inType : outType;
        row.toAssetType = row.kind === 'transfer' ? inType : '';
        row.baseCurrency = String(cell('baseCurrency') || '').trim();
        row.subCurrency = String(cell('subCurrency') || '').trim();
        row.subRate = parseDecimalCell(cell('subRate'));
        row.subAmount = parseDecimalCell(cell('subAmount'));
        row.installmentFlag = parseBoolCell(cell('installmentFlag'));
        row.installmentMonths = parseIntCell(cell('installmentMonths'));
        row.installmentTotalMonths = parseIntCell(cell('installmentTotalMonths'));
        row.registrant = String(cell('registrant') || '').trim();
        if (row.installmentFlag || row.installmentMonths) {
          var im = row.installmentMonths || row.installmentTotalMonths;
          var it = row.installmentTotalMonths || row.installmentMonths;
          row.installmentLabel = '할부' + (im ? ' ' + im + (it && it !== im ? '/' + it : '') + '개월' : '');
        }
      } else {
        assetName = String(cell('asset') || '').trim();
        cardName = String(cell('card') || '').trim();
        var payment = String(cell('payment') || '').trim();
        if (!cardName && !assetName && payment) {
          var c0 = findCardByName(payment);
          if (c0) cardName = payment; else assetName = payment;
        }
      }
      row.assetName = assetName; row.cardName = cardName; row.toAssetName = toAssetName;
      row.bookName = String(cell('book') || '').trim();
      row.bookId = row.bookName ? (store.books.filter(function (b) { return b.name === row.bookName || normKey(b.name) === normKey(row.bookName) || displayBookName(b) === row.bookName || normKey(displayBookName(b)) === normKey(row.bookName); })[0] || null) : null;
      if (row.bookId) row.bookId = row.bookId.id;
      row.merchant = String(cell('merchant') || '').trim();
      row.memo = String(cell('memo') || '').trim();
      row.tags = p.format === 'hansseu' ? splitTagsCommaOnly(cell('tags')) : splitTags(cell('tags'));
      if (row.baseError) { row.status = 'error'; row.reason = row.baseError; row.include = false; }
      rows.push(row);
    });
    p.rows = rows;
  }

  function reclassifyImport() {
    var p = importPreview;
    if (!p) return;
    var autoEl = byId('impAutoCreate');
    var keepEl = byId('impKeepDup');
    var bookEl = byId('impDefaultBook');
    p.options.autoCreate = autoEl ? autoEl.checked : true;
    p.options.keepDuplicatesInFile = keepEl ? keepEl.checked : false;
    p.options.defaultBookId = bookEl ? bookEl.value : resolveRealBookId(ui.bookId);

    // 기존 해시 / 유사 중복 키
    var existingHash = {};
    var existingSoft = {};
    store.transactions.forEach(function (t) {
      if (t.ingestHash) existingHash[t.ingestHash] = t.id;
      existingSoft[softKey(t.date, t.amount, t.kind, t.merchant)] = t.id;
    });
    var seenHash = {};
    var plan = { categories: {}, assets: {}, cards: {} };

    p.rows.forEach(function (r) {
      r.status = 'new'; r.reason = ''; r.categoryId = null; r.assetId = null; r.toAssetId = null; r.cardId = null;
      r.willCreateCategory = null; r.willCreateAsset = null; r.willCreateToAsset = null; r.willCreateCard = null;

      if (r.baseError) { r.status = 'error'; r.reason = r.baseError; r.include = false; return; }

      // 분류 매칭
      if (r.catName) {
        var c = findCategoryByNames(r.catParent, r.catName);
        if (c) r.categoryId = c.id;
        else if (p.options.autoCreate) {
          var ck = normKey(r.catParent) + '|' + normKey(r.catName);
          r.willCreateCategory = { parent: r.catParent || '미분류', name: r.catName, key: ck };
          plan.categories[ck] = true;
        } else {
          r.status = 'error'; r.reason = '미등록 분류: ' + r.catParent + ' · ' + r.catName; r.include = false; return;
        }
      }
      // 자산 매칭
      if (r.assetName) {
        var a = findAssetByName(r.assetName);
        if (a) r.assetId = a.id;
        else if (p.options.autoCreate) {
          var ak = normKey(r.assetName);
          r.willCreateAsset = { name: r.assetName, key: ak };
          plan.assets[ak] = true;
        } else {
          r.status = 'error'; r.reason = '미등록 자산: ' + r.assetName; r.include = false; return;
        }
      }
      // 카드 매칭
      if (r.cardName) {
        var cd = findCardByName(r.cardName);
        if (cd) r.cardId = cd.id;
        else if (p.options.autoCreate) {
          var cdk = normKey(r.cardName);
          r.willCreateCard = { name: r.cardName, key: cdk };
          plan.cards[cdk] = true;
        } else {
          r.status = 'error'; r.reason = '미등록 카드: ' + r.cardName; r.include = false; return;
        }
      }
      // 이체 도착 자산(함쓰가계부 입금자산)
      if (r.toAssetName) {
        var ta = findAssetByName(r.toAssetName);
        if (ta) r.toAssetId = ta.id;
        else if (p.options.autoCreate) {
          var tak = normKey(r.toAssetName);
          r.willCreateToAsset = { name: r.toAssetName, key: tak };
          plan.assets[tak] = true;
        } else {
          r.status = 'error'; r.reason = '미등록 자산: ' + r.toAssetName; r.include = false; return;
        }
      }
      if (r.kind === 'transfer' && r.assetId && r.toAssetId && r.assetId === r.toAssetId) {
        r.status = 'error'; r.reason = '이체 출금·입금 자산이 같음'; r.include = false; return;
      }

      var effBook = r.bookId || p.options.defaultBookId;
      r.effectiveBookId = effBook;
      r.ingestHash = excelIngestHash(effBook, r);

      if (existingHash[r.ingestHash]) { r.status = 'duplicate'; r.reason = '이미 있는 내역 (해시 일치)'; r.include = false; return; }
      if (seenHash[r.ingestHash]) {
        if (!p.options.keepDuplicatesInFile) { r.status = 'duplicate'; r.reason = '파일 안 중복 행'; r.include = false; return; }
      }
      seenHash[r.ingestHash] = true;

      var sk = softKey(r.date, r.amount, r.kind, r.merchant);
      if (existingSoft[sk]) {
        r.status = 'soft'; r.reason = '중복 의심 (같은 날짜·금액·구분이 이미 있음)';
        r.include = (r.userInclude === true);
        return;
      }
      r.status = 'new';
      r.include = (r.userInclude !== false);
    });
    // 요약 재계산
    p.summary = {
      total: p.rows.length,
      allNew: p.rows.filter(function (r) { return r.status === 'new'; }).length,
      soft: p.rows.filter(function (r) { return r.status === 'soft'; }).length,
      duplicate: p.rows.filter(function (r) { return r.status === 'duplicate'; }).length,
      error: p.rows.filter(function (r) { return r.status === 'error'; }).length,
      included: p.rows.filter(function (r) { return r.include && (r.status === 'new' || r.status === 'soft'); }).length,
      newCats: Object.keys(plan.categories).length,
      newAssets: Object.keys(plan.assets).length,
      newCards: Object.keys(plan.cards).length
    };
  }

  function softKey(date, amount, kind, merchant) {
    return date + '|' + amount + '|' + kind + '|' + normKey(merchant || '');
  }
  function excelIngestHash(bookId, r) {
    var s = 'excel|' + bookId + '|' + r.date + '|' + (r.time || '') + '|' + r.kind + '|' + r.amount + '|' + normKey(r.merchant || '') + '|' + normKey(r.memo || '');
    return SmsJs.sha256Hex ? SmsJs.sha256Hex(s) : simpleHash(s);
  }
  function simpleHash(s) {
    var h1 = 0xdeadbeef, h2 = 0x41c6ce57;
    for (var i = 0; i < s.length; i++) {
      var ch = s.charCodeAt(i);
      h1 = Math.imul(h1 ^ ch, 2654435761);
      h2 = Math.imul(h2 ^ ch, 1597334677);
    }
    h1 = Math.imul(h1 ^ (h1 >>> 16), 2246822507) ^ Math.imul(h2 ^ (h2 >>> 13), 3266489909);
    h2 = Math.imul(h2 ^ (h2 >>> 16), 2246822507) ^ Math.imul(h1 ^ (h1 >>> 13), 3266489909);
    return ('00000000' + (h2 >>> 0).toString(16)).slice(-8) + ('00000000' + (h1 >>> 0).toString(16)).slice(-8);
  }

  function renderImportPreview() {
    var area = byId('impPreviewArea');
    var btn = byId('impApplyBtn');
    if (!area || !importPreview) return;
    var p = importPreview;
    var s = p.summary || {};
    var h = '';
    h += '<div class="alert ' + (s.error > 0 ? 'warn' : 'info') + '">' +
      '📄 <b>' + esc(p.fileName) + '</b> · 시트 <b>' + esc(p.sheetName) + '</b>' + (p.format === 'backup' ? ' · <span class="badge accent">자체 백업 형식</span>' : p.format === 'hansseu' ? ' · <span class="badge accent">함쓰가계부 20컬럼</span>' : ' · <span class="badge">일반 형식</span>') +
      '<div class="mt8 small">전체 <b>' + s.total + '</b>행 · 신규 <b class="okc">' + s.allNew + '</b> · 중복 의심 <b class="warnc">' + s.soft + '</b> · 중복 <b>' + s.duplicate + '</b> · 오류 <b class="exp">' + s.error + '</b> · <b>반영 대상 ' + s.included + '행</b></div>' +
      '<div class="small muted mt4">자동 생성 예정: 분류 ' + s.newCats + ' · 자산 ' + s.newAssets + ' · 카드 ' + s.newCards + '</div>' +
    '</div>';

    // 컬럼 매핑 요약
    var mapParts = [];
    var labels = { date: '날짜', time: '시간', kind: '구분', amount: '금액', parent: '분류그룹(대분류)', child: '분류(소분류)', category: '분류(단일)', asset: '자산', card: '카드', payment: '결제수단', book: '가계부', merchant: '내용/가맹점', memo: '메모', tags: '태그', baseCurrency: '기본통화', subCurrency: '보조통화', subRate: '보조통화환율', subAmount: '보조통화금액', outAssetType: '출금자산유형', outAsset: '출금자산', inAssetType: '입금자산유형', inAsset: '입금자산', installmentFlag: '할부여부', installmentMonths: '할부개월', installmentTotalMonths: '할부총개월', registrant: '등록자' };
    Object.keys(labels).forEach(function (f) {
      if (p.mapping[f] != null) mapParts.push('<span class="tag blue">' + labels[f] + ' ← ' + esc(p.headers[p.mapping[f]]) + '</span>');
    });
    h += '<div class="small ink2 mt8 mb8">컬럼 매핑: ' + (mapParts.join(' ') || '없음') + ((p.mapping.date == null || p.mapping.kind == null || p.mapping.amount == null) ? ' <span class="exp bold">⚠️ 필수 열(날짜·구분·금액) 중 빠진 것이 있습니다</span>' : '') + '</div>';

    // 미리보기 테이블 (최대 80행)
    var show = p.rows.slice(0, 80);
    h += '<div class="preview-scroll"><table class="preview-table"><thead><tr><th>포함</th><th>행</th><th>처리</th><th>날짜</th><th>구분</th><th class="num">금액</th><th>분류</th><th>가맹점</th><th>카드/자산</th><th>메모·태그</th><th>가계부</th></tr></thead><tbody>';
    show.forEach(function (r, idx) {
      var canToggle = r.status === 'new' || r.status === 'soft';
      var badge = r.status === 'new' ? '<span class="badge ok">신규</span>' : r.status === 'soft' ? '<span class="badge warn">의심</span>' : r.status === 'duplicate' ? '<span class="badge">중복</span>' : '<span class="badge expense">오류</span>';
      var reason = r.reason ? ' <span class="small muted">' + esc(r.reason) + '</span>' : '';
      var catTxt = r.catName ? ((r.catParent && r.catParent !== '미분류' ? r.catParent + ' · ' : '') + r.catName + (r.willCreateCategory ? ' (생성)' : '')) : '-';
      var payTxt = r.cardName ? r.cardName + (r.willCreateCard ? ' (생성)' : '') : r.assetName ? r.assetName + (r.willCreateAsset ? ' (생성)' : '') : '-';
      if (r.kind === 'transfer') payTxt = (r.assetName || '-') + ' → ' + (r.toAssetName ? r.toAssetName + (r.willCreateToAsset ? ' (생성)' : '') : '?');
      var noteParts = [];
      if (r.memo) noteParts.push(r.memo);
      if (r.tags && r.tags.length) noteParts.push(r.tags.map(function (t) { return '#' + t; }).join(' '));
      if (r.installmentLabel) noteParts.push(r.installmentLabel);
      if (r.subCurrency && !/^KRW$/i.test(r.subCurrency)) noteParts.push('외화 ' + r.subCurrency + (r.subAmount != null ? ' ' + r.subAmount : '') + (r.subRate != null ? ' × ' + r.subRate : ''));
      if (r.registrant) noteParts.push('등록자 ' + r.registrant);
      var noteTxt = noteParts.join(' · ');
      h += '<tr class="' + (r.include ? '' : 'excluded') + '" data-import-row="' + idx + '">' +
        '<td>' + (canToggle ? '<input type="checkbox" data-import-toggle="' + idx + '"' + (r.include ? ' checked' : '') + ' aria-label="포함">' : '') + '</td>' +
        '<td>' + r.rowNo + '</td>' +
        '<td>' + badge + reason + '</td>' +
        '<td>' + esc(r.date || '-') + (r.time ? ' ' + esc(r.time) : '') + '</td>' +
        '<td>' + esc(KIND_LABEL[r.kind] || r.kind || '-') + '</td>' +
        '<td class="num">' + (r.amount ? fmtNum(r.amount) : '-') + '</td>' +
        '<td>' + esc(catTxt) + '</td>' +
        '<td>' + esc(r.merchant || '-') + '</td>' +
        '<td>' + esc(payTxt) + '</td>' +
        '<td class="small">' + esc(noteTxt || '-') + '</td>' +
        '<td>' + esc(r.effectiveBookId ? bookName(r.effectiveBookId) : '-') + '</td>' +
      '</tr>';
    });
    h += '</tbody></table></div>';
    if (p.rows.length > show.length) h += '<div class="note mt4">미리보기는 앞 80행만 표시합니다 (전체 ' + p.rows.length + '행은 모두 검사·반영됩니다).</div>';
    area.innerHTML = h;
    if (btn) btn.disabled = !(s.included > 0);
  }

  async function applyImport() {
    var p = importPreview;
    if (!p) return;
    reclassifyImport();
    var included = p.rows.filter(function (r) { return r.include && (r.status === 'new' || r.status === 'soft'); });
    if (!included.length) { toast('반영할 행이 없습니다', 'err'); return; }
    if (p.mapping.date == null || p.mapping.kind == null || p.mapping.amount == null) { toast('필수 열(날짜·구분·금액)이 매핑되지 않았습니다', 'err'); return; }
    var autoCreate = p.options.autoCreate;
    var batchId = uid('batch');
    var created = { categories: 0, assets: 0, cards: 0 };
    var catCache = {}, assetCache = {}, cardCache = {};
    var inserted = 0;
    included.forEach(function (r) {
      var bookId = r.bookId || p.options.defaultBookId || resolveRealBookId(ui.bookId);
      if (!bookId || isAllBooks(bookId) || !store.books.some(function (b) { return b.id === bookId; })) bookId = BOOK_SOEUN;
      // 분류
      var categoryId = r.categoryId;
      if (!categoryId && r.catName && autoCreate) {
        var ck = normKey(r.catParent) + '|' + normKey(r.catName);
        if (catCache[ck]) categoryId = catCache[ck];
        else {
          var ex = findCategoryByNames(r.catParent, r.catName);
          if (ex) categoryId = ex.id;
          else {
            var parentName = r.catParent || '미분류';
            var nc = { id: uid('cat'), bookId: null, parent: parentName, name: r.catName, kind: r.kind === 'income' ? 'income' : 'expense', savings: inferSavings(parentName, r.catName), sortOrder: nextCategorySortOrder(parentName), active: true };
            store.categories.push(nc); categoryId = nc.id; created.categories += 1;
          }
          catCache[ck] = categoryId;
        }
      }
      // 자산
      var assetId = r.assetId;
      if (!assetId && r.assetName && autoCreate) {
        var ak = normKey(r.assetName);
        if (assetCache[ak]) assetId = assetCache[ak];
        else {
          var ea = findAssetByName(r.assetName);
          if (ea) assetId = ea.id;
          else {
            var na = { id: uid('as'), name: r.assetName, type: /현금/.test(r.assetName) ? 'cash' : /적금|예금/.test(r.assetName) ? 'savings' : 'bank_account', institution: '', accountMasked: '', initialBalance: 0, memo: 'Excel 가져오기로 생성' };
            store.assets.push(na); assetId = na.id; created.assets += 1;
          }
          assetCache[ak] = assetId;
        }
      }
      // 이체 도착 자산
      var toAssetId = r.toAssetId;
      if (!toAssetId && r.toAssetName && autoCreate) {
        var tak = normKey(r.toAssetName);
        if (assetCache[tak]) toAssetId = assetCache[tak];
        else {
          var eta = findAssetByName(r.toAssetName);
          if (eta) toAssetId = eta.id;
          else {
            var nta = { id: uid('as'), name: r.toAssetName, type: /현금/.test(r.toAssetName) ? 'cash' : /적금|예금/.test(r.toAssetName) ? 'savings' : 'bank_account', institution: '', accountMasked: '', initialBalance: 0, memo: 'Excel 가져오기로 생성' };
            store.assets.push(nta); toAssetId = nta.id; created.assets += 1;
          }
          assetCache[tak] = toAssetId;
        }
      }
      // 카드
      var cardId = r.cardId;
      if (!cardId && r.cardName && autoCreate) {
        var cdk = normKey(r.cardName);
        if (cardCache[cdk]) cardId = cardCache[cdk];
        else {
          var ec = findCardByName(r.cardName);
          if (ec) cardId = ec.id;
          else {
            var issuer = ISSUERS.filter(function (x) { return x !== '기타' && r.cardName.indexOf(x.replace('페이', '')) >= 0; })[0] || '기타';
            var ncd = { id: uid('cd'), name: r.cardName, issuer: issuer, type: 'credit', last4: null, defaultBookId: bookId, monthlyTarget: 0, perfStartDay: 1, paymentDay: null, instant: false, settlementAssetId: null, settlementDay: null, color: '#475569', memo: 'Excel 가져오기로 생성' };
            store.cards.push(ncd); cardId = ncd.id; created.cards += 1;
          }
          cardCache[cdk] = cardId;
        }
      }
      var cardObj = cardId ? store.cards.filter(function (c) { return c.id === cardId; })[0] : null;
      var isInstant = !!(cardObj && (cardObj.instant === true || cardObj.is_instant_settlement === true));
      var t = {
        id: uid('tx'),
        bookId: bookId, date: r.date, time: r.time || null, kind: r.kind, amount: r.amount,
        categoryId: categoryId || null, assetId: assetId || null, toAssetId: r.kind === 'transfer' ? (toAssetId || null) : null, cardId: cardId || null,
        merchant: r.merchant || '', memo: r.memo || '', tags: r.tags || [],
        instant: isInstant, settlementStatus: isInstant ? 'unsettled' : 'none', settledDate: null,
        installmentLabel: r.installmentLabel || null,
        subCurrency: r.subCurrency || null, subRate: r.subRate == null ? null : r.subRate, subAmount: r.subAmount == null ? null : r.subAmount,
        registrant: r.registrant || null,
        recurringRuleId: null, source: 'excel_import', ingestHash: r.ingestHash || null, rawSms: null,
        importBatchId: batchId, createdAt: new Date().toISOString()
      };
      store.transactions.push(t);
      inserted += 1;
    });
    var batch = {
      id: batchId, fileName: p.fileName, source: p.format === 'backup' ? 'couple_ledger_backup' : 'hansseu_excel',
      at: new Date().toISOString(), rowCount: p.rows.length, inserted: inserted, skipped: p.rows.length - inserted, created: created
    };
    store.importBatches = store.importBatches || [];
    store.importBatches.push(batch);
    var pSync = persist();
    importPreview = null;
    closeModal();
    ui.view = 'settings';
    ui.settingsTab = 'excel';
    renderApp();
    window.scrollTo(0, 0);
    if (isSupabaseSession()) {
      toast('Supabase DB에 ' + inserted + '건 반영 중…', 'ok');
      await pSync;
      // 동기화 실패 시 scheduleSupabaseSync 가 DB 기준으로 되돌리므로 batch 가 사라진다.
      var stillThere = (store.importBatches || []).some(function (b) { return b.id === batchId; });
      if (!stillThere) return;
    }
    toast('Excel에서 ' + inserted + '건을 반영했습니다 (건너뜀 ' + (batch.rowCount - inserted) + '건)', 'ok');
  }

  async function rollbackImportConfirm(batchId) {
    var batch = (store.importBatches || []).filter(function (b) { return b.id === batchId; })[0];
    if (!batch) { closeModal(); return; }
    if (isSupabaseSession()) {
      try {
        // 실제 DB: import_batch_id 기준으로 거래를 먼저 삭제한 뒤 배치 기록을 삭제한다.
        var res1 = await supaFetch('/rest/v1/ledger_transactions?import_batch_id=eq.' + encodeURIComponent(batchId), { method: 'DELETE' });
        if (!res1.ok) throw await supaJson(res1, 'rollback transactions').catch(function (e) { throw e; });
        var res2 = await supaFetch('/rest/v1/ledger_import_batches?id=eq.' + encodeURIComponent(batchId), { method: 'DELETE' });
        if (!res2.ok) await supaJson(res2, 'rollback batch');
      } catch (e) {
        if (e && e.auth) return;
        console.error('rollback failed:', e);
        toast('되돌리기 실패: ' + friendlyDbError(e), 'err');
        return;
      }
      var beforeDb = store.transactions.length;
      store.transactions = store.transactions.filter(function (t) { return t.importBatchId !== batchId; });
      var removedDb = beforeDb - store.transactions.length;
      store.importBatches = store.importBatches.filter(function (b) { return b.id !== batchId; });
      lastSynced = snapshotStore(store);
      SYNC_STATE.lastSyncAt = Date.now();
      closeModal(); renderApp();
      toast(removedDb + '건을 되돌렸습니다', 'ok');
      return;
    }
    var before = store.transactions.length;
    store.transactions = store.transactions.filter(function (t) { return t.importBatchId !== batchId; });
    var removed = before - store.transactions.length;
    store.importBatches = store.importBatches.filter(function (b) { return b.id !== batchId; });
    persist(); closeModal(); renderApp();
    toast(removed + '건을 되돌렸습니다', 'ok');
  }

  function rollbackImport(batchId) {
    var batch = (store.importBatches || []).filter(function (b) { return b.id === batchId; })[0];
    if (!batch) return;
    confirmDialog(
      '가져오기 되돌리기',
      '<b>' + esc(batch.fileName) + '</b> 로 반영한 <b>' + batch.inserted + '건</b>을 모두 삭제할까요?<br><span class="muted">이 배치(importBatchId)로 들어온 거래만 삭제됩니다.' + (isSupabaseSession() ? ' 실제 DB에서도 삭제됩니다.' : '') + '</span>',
      '되돌리기',
      function () { rollbackImportConfirm(batchId); },
      true
    );
  }

  // ===========================================================================
  // 22. 이벤트 처리
  // ===========================================================================
  // ---- 태그 일괄 치환/병합 · 전체 초기화 · JSON 백업/복원 ----
  function applyTagBulk(fromTag, toTag) {
    var affected = 0, otherAffected = 0;
    function swap(arr) {
      var out = [];
      arr.forEach(function (x) { var v = x === fromTag ? toTag : x; if (v && out.indexOf(v) < 0) out.push(v); });
      return out;
    }
    store.transactions.forEach(function (t) {
      if (!t.tags || t.tags.indexOf(fromTag) < 0) return;
      t.tags = swap(t.tags); affected += 1;
    });
    (store.todos || []).forEach(function (td) {
      if (!td.tags || td.tags.indexOf(fromTag) < 0) return;
      td.tags = swap(td.tags); otherAffected += 1;
    });
    (store.memos || []).forEach(function (m) {
      if (!m.tags || m.tags.indexOf(fromTag) < 0) return;
      m.tags = swap(m.tags); otherAffected += 1;
    });
    var meta = tagMeta();
    if (meta[fromTag]) {
      var oldM = meta[fromTag];
      var newM = meta[toTag] || {};
      meta[toTag] = { color: newM.color || oldM.color, favorite: !!(newM.favorite || oldM.favorite), order: newM.order != null ? newM.order : oldM.order };
      delete meta[fromTag];
    }
    var cfg = tagReportsConfig();
    (cfg.groups || []).forEach(function (g) {
      (g.reports || []).forEach(function (rp) { if (rp.tags && rp.tags.length) rp.tags = swap(rp.tags); });
    });
    saveSettingsExtra();
    persist();
    return { txns: affected, other: otherAffected };
  }

  function resetAllData() {
    store.transactions = [];
    store.budgets = [];
    store.recurring = [];
    store.todos = [];
    store.memos = [];
    store.smsRules = [];
    store.importBatches = [];
    store.settings.extra = {};
    store.settings.subCurrency = '';
    saveSettingsExtra();
    resetSelection();
    ui.statsDrill = null;
    ui.catTrendDrill = null;
    persist();
  }

  function exportJsonBackup() {
    var data = {
      app: 'couple-household', version: 1, exportedAt: new Date().toISOString(),
      settings: store.settings, books: store.books, categories: store.categories, assets: store.assets, cards: store.cards,
      transactions: store.transactions, budgets: store.budgets, recurring: store.recurring, smsRules: store.smsRules,
      todos: store.todos, memos: store.memos, importBatches: store.importBatches
    };
    var blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = 'couple-ledger-backup-' + todayYMD() + '.json';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(function () { try { URL.revokeObjectURL(url); } catch (e) { /* ignore */ } }, 1500);
    toast('JSON 백업 파일을 내려받았습니다', 'ok');
  }

  function applyJsonRestore(obj) {
    if (!obj || typeof obj !== 'object' || !Array.isArray(obj.transactions) || !Array.isArray(obj.books) || !Array.isArray(obj.categories)) {
      toast('백업 파일 형식이 올바르지 않습니다', 'err');
      return;
    }
    ['books', 'categories', 'assets', 'cards', 'transactions', 'budgets', 'recurring', 'smsRules', 'todos', 'memos', 'importBatches'].forEach(function (k) {
      if (Array.isArray(obj[k])) store[k] = obj[k];
    });
    if (obj.settings && typeof obj.settings === 'object') {
      var keepMembers = store.members;
      store.settings = Object.assign(defaultSettings(), obj.settings);
      if (!store.settings.extra || typeof store.settings.extra !== 'object') store.settings.extra = {};
      store.settings.subCurrency = store.settings.extra.subCurrency || store.settings.subCurrency || '';
      store.members = keepMembers;
    }
    saveSettingsExtra();
    resetSelection();
    persist();
  }

  function handleAction(action, el, ev) {
    switch (action) {
      case 'login-tab': ui.loginTab = el.dataset.tab; renderLogin(); break;
      case 'enter-demo': enterDemo(); break;
      case 'continue-session': {
        if (!isSupabaseSession()) { handleAuthExpired('저장된 세션이 없습니다. 다시 로그인해 주세요.'); break; }
        ui.loginTab = 'supabase';
        byId('loginRoot').innerHTML = loginLoadingHtml();
        loadFromSupabase().then(function () { enterApp(); startSyncTimers(); }, function (e) {
          if (e && e.auth) return;
          ui.screen = 'login';
          SYNC_STATE.loginNotice = '데이터를 불러오지 못했습니다: ' + friendlyDbError(e);
          renderLogin();
        });
        break;
      }
      case 'logout':
        confirmDialog('로그아웃', '로그아웃하고 로그인 화면으로 돌아갈까요?<br><span class="muted">' + (isSupabaseSession() ? '실제 DB 데이터는 그대로 유지됩니다.' : '데모 데이터(localStorage)는 그대로 유지됩니다.') + '</span>', '로그아웃', function () { logoutToLogin(); }, true);
        break;
      case 'magic-link': supabaseMagicLink(); break;
      case 'sync-now': {
        toast('최신 데이터를 확인 중…');
        refreshFromSupabase({ reason: 'manual', force: true }).then(function () { toast('동기화 완료 · ' + syncStatusLabel(), 'ok'); renderApp(); });
        break;
      }

      case 'set-book': ui.bookId = el.dataset.book; saveUiBook(ui.bookId); ui.cardBoardFilter = 'all'; ui.dayEdit = false; resetSelection(); ui.statsDrill = null; ui.catTrendDrill = null; renderApp(); triggerAutoPostRecurring(ui.month, 'book'); break;
      case 'quick-tx': openTxnEntry({ date: ui.selectedDate, bookId: ui.bookId }); break;
      case 'search-open': navigate('search'); break;
      case 'quick-todo': openTodoSheet(); break;
      case 'quick-memo': openMemoSheet(); break;
      case 'notif-open': openNotifSheet(); break;
      case 'notif-read-all':
        notifReadAll();
        renderApp();
        openNotifSheet();
        toast('모든 알림을 읽음 처리했어요', 'ok');
        break;
      case 'notif-item': notifOpenItem(el.dataset.id); break;
      case 'todo-add': openTodoModal(); break;
      case 'memo-add': openMemoModal(); break;
      case 'todo-toggle': {
        var td0 = store.todos.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (td0) { td0.done = !td0.done; td0.doneAt = td0.done ? new Date().toISOString() : null; persist(); renderApp(); if (byId('todoSheet')) openTodoSheet(); }
        break;
      }
      case 'todo-edit': openTodoModal(el.dataset.id); break;
      case 'todo-delete': {
        var tdid = el.dataset.id;
        confirmDialog('할 일 삭제', '이 할 일을 삭제할까요?', '삭제', function () {
          store.todos = store.todos.filter(function (x) { return x.id !== tdid; });
          persist(); closeModal(); renderApp(); toast('할 일을 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'memo-edit': openMemoModal(el.dataset.id); break;
      case 'memo-open': openMemoModal(el.dataset.id); break;
      case 'memo-sort': ui.memoSort = (ui.memoSort === 'asc') ? 'desc' : 'asc'; openMemoSheet(); break;
      case 'memo-close': closeMemoEditor(); break;
      case 'memo-editor-del': showMemoConfirm('delete'); break;
      case 'memo-confirm-no': hideMemoConfirm(); break;
      case 'memo-confirm-yes': confirmMemoDialog(); break;
      case 'memo-delete': {
        var memid = el.dataset.id;
        confirmDialog('메모 삭제', '이 메모를 삭제할까요?', '삭제', function () {
          store.memos = store.memos.filter(function (x) { return x.id !== memid; });
          persist(); closeModal(); renderApp(); toast('메모를 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'nav': navigate(el.dataset.view); break;
      case 'side-settings': {
        var sideTab = el.dataset.tab || '';
        ui.catDrill = null; ui.settleDrill = null; closeModal(); resetSelection();
        ui.view = 'settings';
        ui.settingsTab = sideTab;
        if (el.dataset.master) ui.masterTab = el.dataset.master;
        renderApp();
        window.scrollTo(0, 0);
        break;
      }
      case 'side-todo-memo': {
        navigate('calendar');
        setTimeout(function () {
          var tmCard = document.getElementById('todoMemoCard');
          if (tmCard && tmCard.scrollIntoView) { try { tmCard.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch (e) { /* ignore */ } }
        }, 60);
        break;
      }
      case 'report-carousel-step': {
        var rcCar = el.closest ? el.closest('.report-carousel') : null;
        if (!rcCar) break;
        var rcTrack = rcCar.querySelector('.rc-track');
        if (!rcTrack) break;
        var rcN = rcTrack.children.length;
        var rcCur = (rcCar.dataset.index != null) ? Number(rcCar.dataset.index) : reportCarouselIndex(rcTrack);
        if (!isFinite(rcCur)) rcCur = 0;
        rcCur = Math.min(rcN - 1, Math.max(0, rcCur));
        goReportCarousel(rcCar, rcCur + Number(el.dataset.dir || 0), true);
        break;
      }
      case 'report-carousel-go': {
        var rcCar2 = el.closest ? el.closest('.report-carousel') : null;
        if (!rcCar2) break;
        goReportCarousel(rcCar2, Number(el.dataset.index || 0), true);
        break;
      }
      case 'open-menu': openMenuSheet(); break;
      case 'summary-opts': openSummaryOptions(); break;
      case 'summary-opt': {
        var optKey = el.dataset.opt;
        var so = summaryOpts();
        if (optKey && Object.prototype.hasOwnProperty.call(so, optKey)) {
          so[optKey] = !so[optKey];
          saveSummaryOpts();
          renderSummary();
          openSummaryOptions();
        }
        break;
      }
      case 'summary-opts-reset': {
        ui.summaryOpts = defaultSummaryOpts();
        saveSummaryOpts();
        renderSummary();
        openSummaryOptions();
        toast('표기옵션을 기본값으로 되돌렸습니다', 'ok');
        break;
      }

      case 'month-prev': setMonth(addMonths(ui.month, -1)); break;
      case 'month-next': setMonth(addMonths(ui.month, 1)); break;
      case 'month-today': ui.month = monthKeyOf(new Date()); ui.selectedDate = todayYMD(); ui.dailyDate = todayYMD(); ui.dayEdit = false; renderApp(); break;

      case 'cal-day': {
        var date = el.dataset.date;
        if (date !== ui.selectedDate) ui.dayEdit = false;
        ui.selectedDate = date;
        ui.dailyDate = date;
        resetSelection();
        if (date.slice(0, 7) !== ui.month) ui.month = date.slice(0, 7);
        renderApp();
        break;
      }
      case 'day-edit-toggle': ui.dayEdit = !ui.dayEdit; renderApp(); break;
      case 'day-order-up': moveDayTxn(el.dataset.id, -1, el.dataset.date); break;
      case 'day-order-down': moveDayTxn(el.dataset.id, 1, el.dataset.date); break;
      case 'toggle-settle': toggleTxnSettle(el.dataset.id); break;
      case 'settle-drill-open': openSettleDrill(el.dataset.filter); break;
      case 'settle-drill-filter': {
        if (ui.settleDrill) {
          ui.settleDrill.filter = el.dataset.filter === 'settled' ? 'settled' : 'unsettled';
          var sdh = settleDrillModalHtml(ui.settleDrill);
          if (sdh) openModal(sdh);
        }
        break;
      }
      case 'tx-add-date': openTxnEntry({ date: el.dataset.date, bookId: ui.bookId }); break;
      case 'tx-edit': openTxnModal({ txnId: el.dataset.id }); break;

      // ---- 풀스크린 신규 내역 입력 (+ 버튼) ----
      case 'entry-date-prev': if (txEntry) setEntryDate(ymd(addDays(parseYMD(txEntry.date), -1))); break;
      case 'entry-date-next': if (txEntry) setEntryDate(ymd(addDays(parseYMD(txEntry.date), 1))); break;
      case 'entry-kind-menu': {
        if (!txEntry) break;
        var km = byId('entryKindMenu');
        if (!km) break;
        var wontShow = km.classList.contains('hide');
        km.classList.toggle('hide', !wontShow);
        txEntry.kindMenu = wontShow;
        break;
      }
      case 'entry-kind': setEntryKind(el.dataset.kind); break;
      case 'entry-inst-toggle': {
        if (!txEntry) break;
        var ip = byId('entryInstPop');
        if (!ip) break;
        var showPop = ip.classList.contains('hide');
        if (showPop) ip.innerHTML = entryInstPopHtml();
        ip.classList.toggle('hide', !showPop);
        txEntry.instOpen = showPop;
        break;
      }
      case 'entry-inst': {
        if (!txEntry) break;
        var months = Number(el.dataset.months) || 0;
        txEntry.installmentMonths = months;
        var il = byId('txEntryForm') ? byId('txEntryForm').querySelector('input[name="installmentLabel"]') : null;
        if (il) il.value = months ? ('할부 ' + months + '개월') : '';
        var ib = byId('entryInstBtn');
        if (ib) ib.textContent = months ? ('할부 ' + months + '개월') : '할부';
        var ipop = byId('entryInstPop');
        if (ipop) { ipop.classList.add('hide'); ipop.innerHTML = entryInstPopHtml(); }
        txEntry.instOpen = false;
        break;
      }
      case 'calc-key':
        if (el.closest('#txEditModal')) txEditCalcPress(el.dataset.key);
        else if (el.closest('#recModal')) recCalcPress(el.dataset.key);
        else calcPress(el.dataset.key);
        break;
      // ---- 분류·카드 2단 선택 팝업 ----
      case 'open-picker': {
        if (document.activeElement && document.activeElement.blur) { try { document.activeElement.blur(); } catch (e) { /* ignore */ } }
        var pf = el.closest('form');
        if (pf) openTxPicker(el.dataset.picker === 'card' ? 'card' : el.dataset.picker === 'asset' ? 'asset' : 'category', pf);
        break;
      }
      case 'picker-close': {
        if (el.classList && el.classList.contains('picker-backdrop') && ev.target && ev.target.closest && ev.target.closest('#txPickerModal')) break;
        closeTxPicker();
        break;
      }
      case 'picker-group':
        if (txPicker) { txPicker.group = el.dataset.group || 'fav'; txPicker.catAddOpen = false; txPicker.directOpen = false; renderTxPicker(); }
        break;
      case 'picker-pick':
        if (txPicker) { txPicker.selected = el.dataset.value || ''; renderTxPicker(); }
        break;
      case 'picker-fav':
        if (txPicker) { togglePickerFav(txPicker.type, el.dataset.key || ''); renderTxPicker(); }
        break;
      case 'picker-edit':
        if (txPicker) { txPicker.edit = !txPicker.edit; if (!txPicker.edit) txPicker.catAddOpen = false; renderTxPicker(); }
        break;
      case 'picker-group-up':
        if (movePickerCategoryGroup(-1, el.dataset.group || '')) { renderTxPicker(); toast('분류 그룹 순서를 변경했습니다', 'ok'); }
        break;
      case 'picker-group-down':
        if (movePickerCategoryGroup(1, el.dataset.group || '')) { renderTxPicker(); toast('분류 그룹 순서를 변경했습니다', 'ok'); }
        break;
      case 'picker-item-up':
        if (movePickerCategoryItem(el.dataset.id || '', -1)) renderTxPicker();
        break;
      case 'picker-item-down':
        if (movePickerCategoryItem(el.dataset.id || '', 1)) renderTxPicker();
        break;
      case 'picker-cat-add':
        if (txPicker) { txPicker.catAddOpen = !txPicker.catAddOpen; renderTxPicker(); }
        break;
      case 'picker-cat-add-cancel':
        if (txPicker) { txPicker.catAddOpen = false; renderTxPicker(); }
        break;
      case 'picker-cat-add-save': {
        if (!txPicker || txPicker.type !== 'category') break;
        var pgSel = byId('pickerCatAddGroup');
        var pgNew = byId('pickerCatAddNewGroup');
        var pName = byId('pickerCatAddName');
        var pKind = byId('pickerCatAddKind');
        var newParent = pgNew ? String(pgNew.value || '').trim() : '';
        var parentName = newParent || (pgSel ? String(pgSel.value || '').trim() : '');
        var catNameNew = pName ? String(pName.value || '').trim() : '';
        var catKindNew = pKind ? String(pKind.value || 'expense') : 'expense';
        if (!parentName || !catNameNew) { toast('그룹과 분류 이름을 입력해 주세요', 'err'); break; }
        if (store.categories.some(function (c) { return c.parent === parentName && c.name === catNameNew; })) { toast('같은 이름의 분류가 이미 있습니다', 'err'); break; }
        // 저축 대분류 아래 분류는 항상 저축(kind='transfer')으로 저장한다.
        var isSavParent = (parentName === SAVINGS_PARENT || catKindNew === 'transfer');
        if (isSavParent) catKindNew = 'transfer';
        var maxSortC = store.categories.reduce(function (m, c) { return Math.max(m, Number(c.sortOrder) || 0); }, 0);
        var newCat = { id: uid('cat'), bookId: null, parent: parentName, name: catNameNew, kind: catKindNew, savings: !!isSavParent, sortOrder: nextCategorySortOrder(parentName), active: true };
        store.categories.push(newCat);
        var txf = byId(txPicker.formId);
        if (txf) {
          var cselAdd = txf.querySelector('select[name="categoryId"]');
          if (cselAdd) {
            var optAdd = document.createElement('option');
            optAdd.value = newCat.id; optAdd.textContent = newCat.name; optAdd.setAttribute('data-kind', catEffectiveKind(newCat));
            cselAdd.appendChild(optAdd);
            syncTxFieldLabels(txf);
            if (txf.id === 'txEntryForm') updateEntryKindUi(txf); else syncTxnForm(txf);
          }
        }
        persist();
        txPicker.catAddOpen = false;
        txPicker.group = parentName;
        txPicker.selected = newCat.id;
        renderTxPicker();
        toast('분류 “' + parentName + ' · ' + catNameNew + '”를 추가했습니다', 'ok');
        break;
      }
      case 'picker-direct': {
        if (!txPicker || txPicker.type !== 'card') break;
        if (document.activeElement && document.activeElement.blur) { try { document.activeElement.blur(); } catch (e) { /* ignore */ } }
        txPicker.directOpen = !txPicker.directOpen;
        txPicker.directValue = '';
        renderTxPicker();
        if (txPicker.directOpen) {
          var dinp0 = byId('pickerDirectInput');
          if (dinp0) setTimeout(function () { try { dinp0.focus(); } catch (e) { /* ignore */ } }, 30);
        }
        break;
      }
      case 'picker-direct-apply': {
        if (!txPicker || txPicker.type !== 'card') break;
        var dinp1 = byId('pickerDirectInput');
        var directNm = dinp1 ? String(dinp1.value || '').trim() : '';
        if (!directNm) { toast('카드 이름을 입력해 주세요', 'err'); break; }
        var foundCard = findCardByName(directNm);
        txPicker.selected = foundCard ? foundCard.id : ('direct:' + directNm);
        txPicker.directOpen = false;
        applyPickerSelection();
        closeTxPicker();
        break;
      }
      case 'picker-done':
        if (txPicker && txPicker.selected) { applyPickerSelection(); closeTxPicker(); }
        break;
      case 'tx-quick-book': {
        var qform = el.closest('form');
        if (!qform) break;
        var bsel = qform.querySelector('select[name="bookId"]');
        if (bsel) bsel.value = el.dataset.book || '';
        syncTxFieldLabels(qform);
        break;
      }
      case 'calc-show': {
        var em = byId('txEntry');
        if (!em) break;
        if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
        if (txEntry && txEntry.osKeyboard) txEntry.osKeyboard = false;
        em.classList.remove('kp-hidden');
        updateEntryCalcUi();
        break;
      }
      case 'calc-toggle-os': {
        if (!txEntry) break;
        txEntry.osKeyboard = !txEntry.osKeyboard;
        var em2 = byId('txEntry');
        if (em2) em2.classList.remove('kp-hidden');
        updateEntryCalcUi();
        if (txEntry.osKeyboard) {
          var nat = em2 ? em2.querySelector('.entry-amount-native') : null;
          if (nat) setTimeout(function () { try { nat.focus(); nat.select(); } catch (e) {} }, 20);
        }
        break;
      }
      case 'fav-cat': {
        if (!txEntry) break;
        var formF = byId('txEntryForm');
        if (!formF) break;
        var cs = formF.querySelector('select[name="categoryId"]');
        if (cs) cs.value = el.dataset.id || '';
        txEntry.extraTouched = true;
        syncTxFieldLabels(formF);
        updateFavActive(formF);
        break;
      }
      case 'fav-tag': {
        if (!txEntry) break;
        var formT = byId('txEntryForm');
        if (!formT) break;
        var ti = formT.querySelector('input[name="tags"]');
        if (ti) {
          var tg = el.dataset.tag || '';
          var curTags = splitTags(ti.value);
          var pos = curTags.indexOf(tg);
          if (pos >= 0) curTags.splice(pos, 1); else curTags.push(tg);
          ti.value = curTags.join(', ');
        }
        txEntry.extraTouched = true;
        updateFavActive(formT);
        break;
      }
      case 'entry-tag-focus': {
        var ft = byId('txEntryForm') ? byId('txEntryForm').querySelector('input[name="tags"]') : null;
        if (ft) ft.focus();
        break;
      }
      case 'tx-delete': {
        var tid = el.dataset.id;
        var tt = txnById(tid);
        if (!tt) break;
        var fromDrill = !!ui.catDrill;
        var fromSettleDrill = !!ui.settleDrill;
        confirmDialog('내역 삭제', '<b>' + esc(txnTitle(tt)) + '</b> · ' + fmtWon(tt.amount) + ' (' + esc(tt.date) + ') 내역을 삭제할까요?', '삭제', function () {
          store.transactions = store.transactions.filter(function (x) { return x.id !== tid; });
          persist(); closeModal(); renderApp(); toast('삭제했습니다', 'ok');
          if (fromDrill) reopenCatDrillIfAny();
          else if (fromSettleDrill) reopenSettleDrillIfAny();
        }, true);
        break;
      }
      case 'daily-prev': resetSelection(); ui.dailyDate = ymd(addDays(parseYMD(ui.dailyDate), -1)); renderApp(); break;
      case 'daily-next': resetSelection(); ui.dailyDate = ymd(addDays(parseYMD(ui.dailyDate), 1)); renderApp(); break;
      case 'daily-today': resetSelection(); ui.dailyDate = todayYMD(); renderApp(); break;

      case 'search-reset': ui.search = { from: '', to: '', q: '', category: '', tag: '', card: '', registrant: '', min: '', max: '', scope: 'book' }; renderApp(); break;

      case 'asset-add': openAssetModal(); break;
      case 'asset-edit': openAssetModal(el.dataset.id); break;
      case 'asset-delete': {
        var aid = el.dataset.id;
        var a = assetById(aid);
        if (!a) break;
        if (isSupabaseSession()) {
          var usedAsTransferTarget = store.transactions.filter(function (t) { return t.kind === 'transfer' && t.toAssetId === aid; });
          if (usedAsTransferTarget.length) {
            toast('이체 도착 계좌로 쓰인 내역 ' + usedAsTransferTarget.length + '건이 있어 삭제할 수 없습니다. 해당 내역을 먼저 수정해 주세요.', 'err');
            break;
          }
        }
        confirmDialog('자산 삭제', '<b>' + esc(a.name) + '</b> 자산을 삭제할까요?<br><span class="muted">이 자산을 쓰는 거래의 자산 표시만 비워집니다.</span>', '삭제', function () {
          store.assets = store.assets.filter(function (x) { return x.id !== aid; });
          store.transactions.forEach(function (t) { if (t.assetId === aid) t.assetId = null; if (t.toAssetId === aid) t.toAssetId = null; });
          store.cards.forEach(function (c) { if (c.settlementAssetId === aid) c.settlementAssetId = null; });
          persist(); closeModal(); renderApp(); toast('자산을 삭제했습니다', 'ok');
        }, true);
        break;
      }

      case 'settle': {
        var st = txnById(el.dataset.id);
        if (st) { st.settlementStatus = 'settled'; st.settledDate = todayYMD(); persist(); renderApp(); toast('정산 완료로 표시했습니다', 'ok'); }
        break;
      }
      case 'unsettle': {
        var ut = txnById(el.dataset.id);
        if (ut) { ut.settlementStatus = 'unsettled'; ut.settledDate = null; persist(); renderApp(); toast('정산을 취소했습니다'); }
        break;
      }
      case 'board-filter': ui.cardBoardFilter = el.dataset.card; renderApp(); break;
      case 'goto-cards-manage': ui.view = 'settings'; ui.settingsTab = 'master'; ui.masterTab = 'cards'; renderApp(); window.scrollTo(0, 0); break;

      case 'budget-add': openBudgetModal(); break;
      case 'budget-edit': openBudgetModal(el.dataset.id); break;
      case 'budget-delete': {
        var bid = el.dataset.id;
        confirmDialog('예산 삭제', '이 예산 항목을 삭제할까요?', '삭제', function () {
          store.budgets = store.budgets.filter(function (x) { return x.id !== bid; });
          persist(); closeModal(); renderApp(); toast('예산을 삭제했습니다', 'ok');
        }, true);
        break;
      }

      case 'stats-kind': ui.statsKind = el.dataset.val; ui.statsDrill = null; renderApp(); break;
      case 'stats-level': ui.statsLevel = el.dataset.val; ui.statsDrill = null; renderApp(); break;
      case 'stats-mode': ui.statsMode = el.dataset.val; ui.statsDrill = null; renderApp(); break;
      case 'stats-user': {
        var su = el.dataset.user;
        if (su === '소이' || su === '은호') {
          if (!ui.statsUsers) ui.statsUsers = { '소이': true, '은호': true };
          ui.statsUsers[su] = !(ui.statsUsers[su] !== false);
          renderApp();
        }
        break;
      }
      case 'stats-drill': {
        var dkey = el.dataset.key;
        if (ui.statsDrill && ui.statsDrill.level === (ui.statsLevel || 'group') && ui.statsDrill.key === dkey) { ui.statsDrill = null; }
        else {
          var lbl = '';
          var sample = null, lvl = ui.statsLevel || 'group';
          var rng = periodRange(ui.month);
          var cands = txnsFor(ui.bookId, rng.from, rng.to).filter(function (t) { return t.kind === (ui.statsKind || 'expense'); });
          for (var ci = 0; ci < cands.length; ci++) { if (statsGroupKey(cands[ci], lvl) === dkey) { sample = cands[ci]; break; } }
          lbl = sample ? statsGroupLabel(sample, lvl, dkey) : (lvl === 'cat' ? '분류' : dkey);
          ui.statsDrill = { level: lvl, key: dkey, label: lbl };
        }
        renderApp();
        break;
      }
      case 'stats-drill-clear': ui.statsDrill = null; renderApp(); break;
      case 'tag-period': ui.tagPeriod = el.dataset.period; renderApp(); break;
      case 'tag-report-tab': ui.tagReportTab = el.dataset.tab || 'category'; ui.catTrendDrill = null; ui.reportCarouselPos = {}; ui.reportCarouselFocus = null; renderApp(); break;
      case 'cat-trend-drill': {
        var ctdGroup = el.dataset.group || '', ctdReport = el.dataset.report || '', ctdMonth = el.dataset.month || '';
        var curCtd = ui.catTrendDrill;
        var fromChart = !!(el.classList && el.classList.contains('ct-chart-col'));
        if (fromChart && el.closest) {
          var ctSc = el.closest('.ct-chart-scroll');
          if (ctSc) { ui.ctChartScroll = ui.ctChartScroll || {}; ui.ctChartScroll[ctdReport] = ctSc.scrollLeft; }
        }
        var openingCtd = !(curCtd && curCtd.groupId === ctdGroup && curCtd.reportId === ctdReport && curCtd.month === ctdMonth);
        if (openingCtd) ui.catTrendDrill = { groupId: ctdGroup, reportId: ctdReport, month: ctdMonth };
        else ui.catTrendDrill = null;
        renderApp();
        if (fromChart && openingCtd) {
          setTimeout(function () {
            var dpanel = document.getElementById('catTrendDrillPanel');
            if (dpanel && dpanel.scrollIntoView) {
              try { dpanel.scrollIntoView({ block: 'center', behavior: 'smooth' }); }
              catch (e) { try { dpanel.scrollIntoView(); } catch (e2) { /* ignore */ } }
            }
          }, 40);
        }
        break;
      }
      case 'cat-trend-drill-close': ui.catTrendDrill = null; renderApp(); break;
      case 'cat-drill-parent': {
        openCatDrill({ groupId: el.dataset.group, reportId: el.dataset.report, parent: el.dataset.parent, catKey: null, catName: null });
        break;
      }
      case 'cat-drill-cat': {
        openCatDrill({ groupId: el.dataset.group, reportId: el.dataset.report, parent: el.dataset.parent, catKey: el.dataset.key || '', catName: el.dataset.cat || '' });
        break;
      }
      case 'card-drill': {
        openCatDrill({ groupId: el.dataset.group, reportId: el.dataset.report, cardKey: el.dataset.cardKey || '', cardName: el.dataset.cardName || '' });
        break;
      }
      case 'card-tab-drill': {
        openCatDrill({ cardTab: true, cardId: el.dataset.cardId || '', cardName: el.dataset.cardName || '', month: ui.month });
        break;
      }
      case 'tag-report-edit-toggle': ui.tagReportEdit = !ui.tagReportEdit; renderApp(); break;
      case 'tag-report-up': if (moveTagReport(el.dataset.group, el.dataset.id, -1)) { renderApp(); toast('보고서 순서를 변경했습니다', 'ok'); } break;
      case 'tag-report-down': if (moveTagReport(el.dataset.group, el.dataset.id, 1)) { renderApp(); toast('보고서 순서를 변경했습니다', 'ok'); } break;
      case 'tag-search': {
        ui.search = { from: '', to: '', q: '', category: '', tag: el.dataset.tag, min: '', max: '', scope: 'book' };
        navigate('search');
        break;
      }

      case 'settings-tab': ui.settingsTab = el.dataset.tab || ''; renderApp(); window.scrollTo(0, 0); break;
      case 'master-tab': ui.masterTab = el.dataset.tab; renderApp(); break;

      // ---- 태그 리포트 커스텀 그룹 / 리포트 ----
      case 'tag-group-add': openTagGroupModal(); break;
      case 'tag-group-edit': openTagGroupModal(el.dataset.id); break;
      case 'tag-group-del': {
        var gidDel = el.dataset.id;
        var ggDel = tagReportsConfig().groups.filter(function (x) { return x.id === gidDel; })[0];
        if (!ggDel) break;
        confirmDialog('보고서 그룹 삭제', '<b>' + esc(ggDel.name) + '</b> 그룹과 그 안의 리포트 ' + (ggDel.reports || []).length + '개를 삭제할까요?', '삭제', function () {
          var cfgD = tagReportsConfig();
          cfgD.groups = cfgD.groups.filter(function (x) { return x.id !== gidDel; });
          saveSettingsExtra(); persist(); closeModal(); renderApp(); toast('보고서 그룹을 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'tag-report-add': openTagReportModal(el.dataset.group); break;
      case 'tag-report-edit': openTagReportModal(el.dataset.group, el.dataset.id); break;
      case 'tag-hidden-open': openTagHiddenModal(); break;
      case 'tag-hidden-edit': {
        var hgId = el.dataset.group || '', hrId = el.dataset.report || '';
        if (hrId) openTagReportModal(hgId, hrId); else openTagGroupModal(hgId);
        break;
      }
      case 'tag-report-del': {
        var rgDel = el.dataset.group, rpDel = el.dataset.id;
        confirmDialog('보고서 삭제', '이 리포트를 삭제할까요?', '삭제', function () {
          var cfgR = tagReportsConfig();
          var gR = cfgR.groups.filter(function (x) { return x.id === rgDel; })[0];
          if (gR) gR.reports = (gR.reports || []).filter(function (x) { return x.id !== rpDel; });
          saveSettingsExtra(); persist(); closeModal(); renderApp(); toast('보고서를 삭제했습니다', 'ok');
        }, true);
        break;
      }

      // ---- 태그 속성 관리 (색상 · 즐겨찾기 · 순서) ----
      case 'tag-fav': {
        var ftg = el.dataset.tag;
        var fm = tagMetaOf(ftg);
        fm.favorite = !fm.favorite;
        if (fm.favorite && fm.order == null) {
          var ords = Object.keys(tagMeta()).map(function (k) { return Number(tagMeta()[k].order) || 0; });
          fm.order = (ords.length ? Math.max.apply(null, ords) : 0) + 1;
        }
        saveSettingsExtra(); persist(); renderApp();
        toast('#' + ftg + (fm.favorite ? ' 즐겨찾기 고정' : ' 즐겨찾기 해제'), 'ok');
        break;
      }
      case 'tag-color': {
        var ctg = el.dataset.tag;
        var curColor = tagColor(ctg);
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('#' + ctg + ' 색상') +
          '<div class="color-swatches">' + TAG_PALETTE.map(function (pc) {
            return '<button type="button" class="color-swatch' + (pc.toLowerCase() === String(curColor).toLowerCase() ? ' sel' : '') + '" style="background:' + pc + '" data-action="tag-color-set" data-tag="' + esc(ctg) + '" data-color="' + pc + '" aria-label="색상 ' + pc + '"></button>';
          }).join('') + '</div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">닫기</button></div></div></div>'
        );
        break;
      }
      case 'tag-color-set': {
        var stg = el.dataset.tag;
        var sm2 = tagMetaOf(stg);
        sm2.color = el.dataset.color;
        saveSettingsExtra(); persist(); closeModal(); renderApp();
        toast('#' + stg + ' 색상을 변경했습니다', 'ok');
        break;
      }
      case 'tag-move': {
        var mtg = el.dataset.tag;
        var dir = Number(el.dataset.dir) || 0;
        var listT = allKnownTags();
        var idxT = listT.indexOf(mtg);
        var swapT = idxT + dir;
        if (idxT >= 0 && swapT >= 0 && swapT < listT.length) {
          listT.forEach(function (tg, i) { tagMetaOf(tg).order = i + 1; });
          var ao = tagMetaOf(listT[idxT]).order, bo = tagMetaOf(listT[swapT]).order;
          tagMetaOf(listT[idxT]).order = bo; tagMetaOf(listT[swapT]).order = ao;
          saveSettingsExtra(); persist(); renderApp();
        }
        break;
      }
      case 'tag-add': {
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('태그 추가') +
          '<form data-form="tag-add" class="stack">' +
            '<div class="field"><label>태그 이름</label><input class="input" name="name" maxlength="40" required placeholder="예: 육아"></div>' +
            '<div class="field"><label>색상</label><select class="select" name="color">' + TAG_PALETTE.map(function (pc, i) { return '<option value="' + pc + '">색상 ' + (i + 1) + ' (' + pc + ')</option>'; }).join('') + '</select></div>' +
            '<label class="row small bold" style="cursor:pointer"><input type="checkbox" name="favorite"> 즐겨 찾는 태그로 고정 (입력 화면 칩)</label>' +
            '<div class="form-error alert err hide"></div>' +
            '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">추가</button></div>' +
          '</form></div></div>'
        );
        break;
      }

      // ---- 내역 목록 선택 모드 (일괄 삭제 · 분류/태그 변경) ----
      case 'select-mode': {
        var scSel = el.dataset.scope || 'day';
        if (ui.select && ui.select.on && ui.select.scope === scSel) resetSelection();
        else ui.select = { on: true, scope: scSel, ids: [] };
        renderApp();
        break;
      }
      case 'select-mode-off': resetSelection(); renderApp(); break;
      case 'select-toggle': {
        if (!ui.select || !ui.select.on) break;
        var stid = el.dataset.id;
        var posS = ui.select.ids.indexOf(stid);
        if (posS >= 0) ui.select.ids.splice(posS, 1); else ui.select.ids.push(stid);
        renderApp();
        break;
      }
      case 'select-all': {
        var scopeSel = el.dataset.scope || (ui.select && ui.select.scope) || 'day';
        var allSel;
        if (scopeSel === 'daily') {
          var rrAll = periodRange(ui.month);
          allSel = store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId) && t.date >= rrAll.from && t.date <= rrAll.to; }).map(function (t) { return t.id; });
        } else {
          var dsSel = ui.selectedDate;
          allSel = store.transactions.filter(function (t) { return bookTxnMatch(t, ui.bookId) && t.date === dsSel; }).map(function (t) { return t.id; });
        }
        var allOn = allSel.length > 0 && allSel.every(function (x) { return ui.select.ids.indexOf(x) >= 0; });
        ui.select.ids = allOn ? [] : allSel;
        renderApp();
        break;
      }
      case 'select-bulk-cat': {
        if (!ui.select.ids.length) { toast('변경할 내역을 먼저 선택해 주세요', 'err'); break; }
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('선택 ' + ui.select.ids.length + '건 · 분류 일괄 변경') +
          '<form data-form="select-bulk-cat">' +
            '<div class="field"><label>변경할 분류</label><select class="select" name="categoryId">' + categoryOptionsHtml('') + '</select></div>' +
            '<p class="note mt8">선택한 ' + ui.select.ids.length + '건의 분류를 한 번에 바꿉니다. (실제 DB에는 일괄 upsert로 반영)</p>' +
            '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">일괄 변경</button></div>' +
          '</form></div></div>'
        );
        break;
      }
      case 'select-bulk-tag': {
        if (!ui.select.ids.length) { toast('변경할 내역을 먼저 선택해 주세요', 'err'); break; }
        var tagDl = allTags().map(function (tg) { return '<option value="' + esc(tg) + '"></option>'; }).join('');
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('선택 ' + ui.select.ids.length + '건 · 태그 일괄 변경') +
          '<form data-form="select-bulk-tag" class="stack">' +
            '<div class="field"><label>변경 방식</label><select class="select" name="mode">' + optionsHtml([['add', '태그 추가'], ['remove', '태그 제거'], ['replace', '태그 전체 교체']], 'add') + '</select></div>' +
            '<div class="field"><label>태그 (쉼표 구분)</label><input class="input" name="tags" list="bulkTagList" placeholder="예: 장보기, 온라인" required><datalist id="bulkTagList">' + tagDl + '</datalist></div>' +
            '<p class="note">선택한 ' + ui.select.ids.length + '건에 태그를 추가/제거/교체합니다. (실제 DB에는 일괄 upsert로 반영)</p>' +
            '<div class="form-error alert err hide"></div>' +
            '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">일괄 변경</button></div>' +
          '</form></div></div>'
        );
        break;
      }
      case 'select-bulk-dup': {
        var dupSrc = bulkSelectedTxns();
        if (!dupSrc.length) { toast('복제할 내역을 먼저 선택해 주세요', 'err'); break; }
        var ctMapDup = cardTextMap();
        dupSrc.forEach(function (t) {
          var cp = copyTxnObject(t, { bookId: t.bookId, date: t.date });
          if (cp.cardText) ctMapDup[cp.id] = cp.cardText;
          store.transactions.push(cp);
        });
        saveSettingsExtra();
        persist(); resetSelection(); renderApp();
        toast(dupSrc.length + '건을 같은 가계부·날짜에 복제했습니다', 'ok');
        break;
      }
      case 'select-bulk-copy':
      case 'select-bulk-move': {
        var isMoveAct = action === 'select-bulk-move';
        if (!ui.select.ids.length) { toast(isMoveAct ? '이동할 내역을 먼저 선택해 주세요' : '복사할 내역을 먼저 선택해 주세요', 'err'); break; }
        openModal(bulkCopyMoveModalHtml(isMoveAct ? 'move' : 'copy'));
        break;
      }
      case 'select-bulk-delete': {
        var nDel = ui.select.ids.length;
        if (!nDel) { toast('삭제할 내역을 먼저 선택해 주세요', 'err'); break; }
        confirmDialog('선택 내역 삭제', '선택한 <b>' + nDel + '건</b>을 삭제할까요?' + (isSupabaseSession() ? ' <span class="muted">실제 DB에서도 삭제됩니다.</span>' : ''), '삭제', function () {
          var idset = ui.select.ids.slice();
          store.transactions = store.transactions.filter(function (t) { return idset.indexOf(t.id) < 0; });
          persist(); resetSelection(); closeModal(); renderApp(); toast(nDel + '건을 삭제했습니다', 'ok');
        }, true);
        break;
      }

      // ---- 데이터 관리 (JSON 백업 · 전체 초기화 2단계) ----
      case 'json-export': exportJsonBackup(); break;
      case 'reset-all': {
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet" role="dialog" aria-modal="true">' + modalHead('전체 초기화 — 1단계') +
          '<div class="alert err">모든 거래·예산·고정금액·할 일·메모·문자 규칙·가져오기 이력·태그 설정이 삭제됩니다.' + (isSupabaseSession() ? ' 실제 Supabase DB에서도 삭제됩니다.' : '') + '</div>' +
          '<p class="note mt8">계속하려면 아래에 <b>초기화</b>를 정확히 입력해 주세요.</p>' +
          '<div class="field mt8"><label for="resetAllInput">확인 문구</label><input class="input" id="resetAllInput" type="text" placeholder="초기화" autocomplete="off"></div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="button" class="btn danger" id="resetAllStep2Btn" data-action="reset-all-step2" disabled>다음 단계</button></div>' +
          '</div></div>'
        );
        break;
      }
      case 'reset-all-step2': {
        var inp = byId('resetAllInput');
        if (!inp || inp.value.trim() !== '초기화') { toast('“초기화”를 정확히 입력해 주세요', 'err'); break; }
        confirmDialog('전체 초기화 — 최종 확인', '정말로 모든 기록을 삭제할까요?<br><b>이 작업은 되돌릴 수 없습니다.</b>' + (isSupabaseSession() ? ' 실제 DB에서도 모두 삭제됩니다.' : ''), '초기화 실행', function () {
          resetAllData(); closeModal(); renderApp(); toast('전체 데이터를 초기화했습니다', 'ok');
        }, true);
        break;
      }

      case 'cat-order-edit': {
        ui.catOrderEdit = !ui.catOrderEdit;
        renderApp();
        toast(ui.catOrderEdit ? '분류 순서 편집 모드 — ↑ / ↓ 버튼으로 순서를 바꿔 보세요' : '분류 순서 편집을 마쳤습니다', 'ok');
        break;
      }
      case 'cat-group-up':
      case 'cat-group-down': {
        var gDir = el.dataset.action === 'cat-group-up' ? -1 : 1;
        if (moveCategoryGroup(el.dataset.parent || '', gDir, null)) { renderApp(); toast('대분류 순서를 변경했습니다', 'ok'); }
        break;
      }
      case 'cat-item-up':
      case 'cat-item-down': {
        var iDir = el.dataset.action === 'cat-item-up' ? -1 : 1;
        if (moveCategoryItem(el.dataset.id || '', iDir, null)) { renderApp(); toast('소분류 순서를 변경했습니다', 'ok'); }
        break;
      }
      case 'cat-add': openCategoryModal(); break;
      case 'cat-add-sub': openCategoryModal(null, el.dataset.parent || ''); break;
      case 'cat-edit': openCategoryModal(el.dataset.id); break;
      case 'cat-delete': {
        var cid = el.dataset.id;
        var cc = catById(cid);
        if (!cc) break;
        confirmDialog('분류 삭제', '<b>' + esc(cc.parent + ' · ' + cc.name) + '</b> 분류를 삭제할까요?<br><span class="muted">이 분류를 쓰는 거래·고정금액의 분류만 비워지고, 이 분류의 예산 항목은 삭제됩니다.</span>', '삭제', function () {
          store.categories = store.categories.filter(function (x) { return x.id !== cid; });
          store.transactions.forEach(function (t) { if (t.categoryId === cid) t.categoryId = null; });
          store.recurring.forEach(function (r) { if (r.categoryId === cid) r.categoryId = null; });
          store.budgets = store.budgets.filter(function (b) { return b.categoryId !== cid; });
          persist(); closeModal(); renderApp(); toast('분류를 삭제했습니다', 'ok');
        }, true);
        break;
      }

      case 'tag-rename': {
        var oldTag = el.dataset.tag;
        openModal(
          '<div class="modal-backdrop" data-action="modal-close"><div class="modal sheet">' + modalHead('태그 이름 바꾸기') +
          '<form data-form="tag-rename" data-old="' + esc(oldTag) + '"><div class="field"><label>새 태그 이름</label><input class="input" name="newTag" required value="' + esc(oldTag) + '"></div>' +
          '<div class="modal-foot"><button type="button" class="btn" data-action="modal-close">취소</button><button type="submit" class="btn primary">바꾸기</button></div></form></div></div>'
        );
        break;
      }
      case 'tag-delete': {
        var delTag = el.dataset.tag;
        confirmDialog('태그 삭제', '<b>#' + esc(delTag) + '</b> 태그를 모든 내역에서 뗄까요?', '삭제', function () {
          store.transactions.forEach(function (t) { if (t.tags && t.tags.length) t.tags = t.tags.filter(function (x) { return x !== delTag; }); });
          (store.todos || []).forEach(function (td) { if (td.tags && td.tags.length) td.tags = td.tags.filter(function (x) { return x !== delTag; }); });
          (store.memos || []).forEach(function (m) { if (m.tags && m.tags.length) m.tags = m.tags.filter(function (x) { return x !== delTag; }); });
          var metaD = tagMeta();
          if (metaD[delTag]) delete metaD[delTag];
          var cfgDel = tagReportsConfig();
          (cfgDel.groups || []).forEach(function (g) { (g.reports || []).forEach(function (rp) { if (rp.tags && rp.tags.length) rp.tags = rp.tags.filter(function (x) { return x !== delTag; }); }); });
          saveSettingsExtra();
          persist(); closeModal(); renderApp(); toast('태그를 삭제했습니다', 'ok');
        }, true);
        break;
      }

      case 'card-add': openCardModal(); break;
      case 'card-edit': openCardModal(el.dataset.id); break;
      case 'welfare-edit': openWelfareModal(el.dataset.id); break;
      case 'card-move-up':
      case 'card-move-down': {
        var cMoveDir = el.dataset.action === 'card-move-up' ? -1 : 1;
        if (moveCardOrder(el.dataset.id || '', cMoveDir)) { renderApp(); toast('카드 순서를 변경했습니다', 'ok'); }
        break;
      }
      case 'card-delete': {
        var cdid = el.dataset.id;
        var cd0 = cardById(cdid);
        if (!cd0) break;
        confirmDialog('카드 삭제', '<b>' + esc(cd0.name) + '</b> 카드를 삭제할까요?<br><span class="muted">이 카드를 쓰는 거래의 카드 연결만 비워집니다.</span>', '삭제', function () {
          store.cards = store.cards.filter(function (x) { return x.id !== cdid; });
          store.transactions.forEach(function (t) { if (t.cardId === cdid) { t.cardId = null; t.instant = false; t.settlementStatus = 'none'; t.settledDate = null; } });
          store.recurring.forEach(function (r) { if (r.cardId === cdid) r.cardId = null; });
          persist(); closeModal(); renderApp(); toast('카드를 삭제했습니다', 'ok');
        }, true);
        break;
      }

      case 'rec-add': openRecurringModal(); break;
      case 'rec-edit': openRecurringModal(el.dataset.id); break;
      case 'rec-kind-filter': ui.recKind = el.dataset.val || 'all'; renderApp(); break;
      case 'rec-status-filter': ui.recStatus = el.dataset.val || 'all'; renderApp(); break;
      case 'rec-filter-reset': ui.recKind = 'all'; ui.recStatus = 'all'; renderApp(); break;
      case 'rec-toggle': {
        var r0 = store.recurring.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (r0) {
          r0.active = !r0.active;
          persist(); renderApp();
          toast(r0.name + (r0.active ? ' 재개' : ' 중지'));
          if (r0.active && r0.autoPost) triggerAutoPostRecurring(ui.month, 'toggle');
        }
        break;
      }
      case 'rec-toggle-auto': {
        var ra = store.recurring.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (ra) {
          ra.autoPost = !ra.autoPost;
          persist(); renderApp();
          toast(ra.name + ' 자동 반영 ' + (ra.autoPost ? '켜짐' : '꺼짐'));
          if (ra.autoPost && ra.active !== false) triggerAutoPostRecurring(ui.month, 'toggle-auto');
        }
        break;
      }
      case 'rec-post-all': {
        runRecurringPost(ui.month, { manual: true, reason: 'manual' }).then(function (res) {
          if (!res) return;
          var msg = monthLabel(res.month) + ' 고정지출 반영: ' + res.posted + '건 반영';
          if (res.skipped) msg += ' · ' + res.skipped + '건 건너뜀(이미 반영/중복)';
          if (res.ignored) msg += ' · ' + res.ignored + '건 제외(중지/주기 외)';
          if (!res.posted && !res.skipped && !res.ignored) msg = '반영할 고정 금액 규칙이 없습니다';
          toast(msg, res.posted ? 'ok' : undefined);
        }).catch(function (e) {
          if (e && e.auth) return;
          console.error('Recurring manual post failed:', e);
          toast('고정지출 반영 오류: ' + friendlyDbError(e), 'err');
        });
        break;
      }
      case 'rec-delete': {
        var rid = el.dataset.id;
        confirmDialog('고정 금액 삭제', '이 고정 금액 규칙을 삭제할까요? (이미 생성된 거래는 남습니다)', '삭제', function () {
          store.recurring = store.recurring.filter(function (x) { return x.id !== rid; });
          persist(); closeModal(); renderApp(); toast('고정 금액을 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'rec-post': {
        var r1 = store.recurring.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (!r1) break;
        var dup1 = recurringDupReason(r1, ui.month);
        if (dup1 === 'rule') { toast('이번 달(' + monthLabel(ui.month) + ')에는 이미 반영되어 있습니다', 'err'); break; }
        if (dup1 === 'match') { toast('같은 달에 동일한 내역(같은 가계부·금액·이름)이 이미 있어 건너뜁니다', 'err'); break; }
        var t = buildRecurringTxn(r1, ui.month);
        store.transactions.push(t);
        persist(); renderApp();
        toast(r1.name + ' ' + fmtWon(r1.amount) + '을 ' + monthLabel(ui.month) + '에 반영했습니다', 'ok');
        break;
      }
      case 'rec-unpost': {
        var ru = store.recurring.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (!ru) break;
        var monthTx = store.transactions.filter(function (t) { return t.recurringRuleId === ru.id && t.date.slice(0, 7) === ui.month; });
        if (!monthTx.length) { toast('이번 달에 반영된 내역이 없습니다', 'err'); break; }
        var cntR = monthTx.length;
        store.transactions = store.transactions.filter(function (t) { return !(t.recurringRuleId === ru.id && t.date.slice(0, 7) === ui.month); });
        persist(); renderApp();
        toast(ru.name + ' ' + monthLabel(ui.month) + ' 반영을 취소했습니다 (' + cntR + '건)', 'ok');
        break;
      }

      case 'sms-add': openSmsRuleModal(); break;
      case 'sms-edit': openSmsRuleModal(el.dataset.id); break;
      case 'sms-unified-add': openSmsUnifiedModal(); break;
      case 'sms-unified-edit': openSmsUnifiedModal(el.dataset.uid); break;
      case 'sms-unified-up':
      case 'sms-unified-down': {
        var uniGroups = smsUnifiedGroups();
        var uIdx = -1;
        for (var ugi2 = 0; ugi2 < uniGroups.length; ugi2++) { if (uniGroups[ugi2].uid === el.dataset.uid) { uIdx = ugi2; break; } }
        var uNext = uIdx + (el.dataset.action === 'sms-unified-up' ? -1 : 1);
        if (uIdx >= 0 && uNext >= 0 && uNext < uniGroups.length) {
          var uTmp = uniGroups[uIdx]; uniGroups[uIdx] = uniGroups[uNext]; uniGroups[uNext] = uTmp;
          smsApplyUnifiedOrder(uniGroups);
          saveSettingsExtra(); persist(); renderApp();
          toast('문자 자동화 규칙 순서를 바꿨습니다', 'ok');
        }
        break;
      }
      case 'sms-unified-toggle': {
        var uniTogGroups = smsUnifiedGroups();
        var uniTg = null;
        for (var uti = 0; uti < uniTogGroups.length; uti++) { if (uniTogGroups[uti].uid === el.dataset.uid) { uniTg = uniTogGroups[uti]; break; } }
        if (!uniTg) break;
        var uniNextActive = !uniTg.active;
        smsUnifiedGroupRows(uniTg).forEach(function (rec) {
          rec.active = uniNextActive;
          if (rec.is_active != null) delete rec.is_active;
        });
        saveSettingsExtra(); persist(); renderApp();
        toast('“' + uniTg.keyword + '” 규칙을 ' + (uniNextActive ? '켰습니다' : '껐습니다'), 'ok');
        break;
      }
      case 'sms-unified-delete': {
        var uniDelUid = el.dataset.uid;
        var uniDelGroups = smsUnifiedGroups();
        var uniDg = null;
        for (var udi = 0; udi < uniDelGroups.length; udi++) { if (uniDelGroups[udi].uid === uniDelUid) { uniDg = uniDelGroups[udi]; break; } }
        if (!uniDg) break;
        var uniDelDesc = '“' + esc(uniDg.keyword) + '”' + (uniDg.replace ? ' → 제목 “' + esc(uniDg.replace) + '”' : '') + (uniDg.bookId ? ' · ' + esc(bookName(uniDg.bookId)) : '') + (uniDg.categoryId ? ' · ' + esc(smsUnifiedCategoryText(uniDg)) : '');
        confirmDialog('문자 자동화 규칙 삭제', uniDelDesc + ' 규칙을 삭제할까요? (제목 치환 · 가계부 이동 · 분류 자동 지정 연결 설정이 함께 정리됩니다)', '삭제', function () {
          var curGroups = smsUnifiedGroups();
          var curG = null;
          for (var cgi = 0; cgi < curGroups.length; cgi++) { if (curGroups[cgi].uid === uniDelUid) { curG = curGroups[cgi]; break; } }
          if (curG) {
            var curRepIds = {}, curRouteIds = {}, curCatIds = {};
            (curG.replaceRules && curG.replaceRules.length ? curG.replaceRules : (curG.replaceRule ? [curG.replaceRule] : [])).forEach(function (x) { curRepIds[String(x.id)] = true; });
            (curG.routeRules && curG.routeRules.length ? curG.routeRules : (curG.route ? [curG.route] : [])).forEach(function (x) { curRouteIds[String(x.id)] = true; });
            (curG.catRules && curG.catRules.length ? curG.catRules : (curG.catRule ? [curG.catRule] : [])).forEach(function (x) { curCatIds[String(x.id)] = true; });
            store.smsRules = store.smsRules.filter(function (x) { return !curRepIds[String(x.id)]; });
            settingsExtra().smsRoutes = smsRoutes().filter(function (x) { return !curRouteIds[String(x.id)]; });
            settingsExtra().smsCategoryRules = smsCategoryRules().filter(function (x) { return !curCatIds[String(x.id)]; });
            if (curG.groupId) settingsExtra().smsRuleGroups = smsRuleGroupsMeta().filter(function (m) { return !m || String(m.id) !== String(curG.groupId); });
          }
          smsApplyUnifiedOrder(smsUnifiedGroups());
          saveSettingsExtra(); persist(); closeModal(); renderApp(); toast('문자 자동화 규칙을 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'sms-toggle': {
        var sr = store.smsRules.filter(function (x) { return x.id === el.dataset.id; })[0];
        if (sr) { sr.active = !(sr.active !== false); persist(); renderApp(); toast((sr.name || sr.pattern) + (sr.active ? ' 켜짐' : ' 꺼짐')); }
        break;
      }
      case 'sms-delete': {
        var sid = el.dataset.id;
        confirmDialog('문자 규칙 삭제', '이 규칙을 삭제할까요?', '삭제', function () {
          store.smsRules = store.smsRules.filter(function (x) { return x.id !== sid; });
          persist(); closeModal(); renderApp(); toast('문자 규칙을 삭제했습니다', 'ok');
        }, true);
        break;
      }
      case 'sms-test': smsTestRender(); break;
      case 'sms-fill': {
        var input = byId('smsTestInput');
        if (input) {
          var samples = {
            exclude: '[신한카드] 승인 홍*동 39,900원 일시불 12/19 14:32 (주)코웨이 정수기렌탈',
            naver: '[네이버페이] 12/19 14:32 15,000원 결제 승인 스타벅스',
            lotte: '롯데카드(7777)승인 홍길동 24,900원 일시불 12/18 19:20 GS25 역삼점',
            hyundai: 'OOO 님, 현대 네이버 승인 \n100,000원 일시불, 12/16 16:09 \n가맹점명 \n누적500,000원',
            'hyundai-check': 'OOO 님, 현대 체크 승인 \n10,000원 일시불, 11/30 17:26 \n가맹점명',
            'hana6913': '[Web발신]\n하나6913승인 이*호 92,700원 11/20 12:18 비움주식회사 총3,490,125원 잔여9,875원'
          };
          input.value = samples[el.dataset.sample] || '';
          smsTestRender();
        }
        break;
      }

      case 'excel-export': exportBackup(); break;
      case 'excel-template': exportTemplate(); break;
      case 'excel-import-open': openImportModal(); break;
      case 'import-apply': applyImport(); break;
      case 'import-rollback': rollbackImport(el.dataset.id); break;

      case 'reset-demo': {
        if (isSupabaseSession()) { toast('실제 DB 모드에서는 데모 초기화를 사용할 수 없습니다', 'err'); break; }
        confirmDialog('데모 데이터 초기화', '이 브라우저에 저장된 데모 데이터를 모두 지우고 처음 상태로 되돌릴까요?', '초기화', function () {
          try { localStorage.removeItem(LS_STORE); } catch (e) { /* ignore */ }
          store = buildDemoStore(); persist(); closeModal();
          ui.month = monthKeyOf(new Date()); ui.selectedDate = todayYMD(); ui.dailyDate = todayYMD();
          ui.view = 'calendar'; ui.settingsTab = 'general';
          renderApp(); toast('데모 데이터를 초기화했습니다', 'ok');
        }, true);
        break;
      }

      case 'tx-kind': {
        var form = el.closest('form');
        if (form) {
          var kindEl = form.querySelector('input[name="kind"]');
          if (kindEl) kindEl.value = el.dataset.kind;
          var segBtns = form.querySelectorAll('.seg-btn');
          for (var i = 0; i < segBtns.length; i++) segBtns[i].classList.toggle('active', segBtns[i] === el);
          syncTxnForm(form);
        }
        break;
      }
      case 'cat-quick': {
        var qform = el.closest('form');
        if (!qform) break;
        var qsel = qform.querySelector('select[name="categoryId"]');
        if (qsel) {
          qsel.value = el.dataset.id || '';
          if (qform.id === 'txEntryForm' && txEntry) txEntry.extraTouched = true;
          var qkindEl = qform.querySelector('input[name="kind"]');
          applyKindToCategoryField(qform, qkindEl ? qkindEl.value : 'expense');
          syncTxFieldLabels(qform);
          updateFavActive(qform);
          if (qform.id === 'txEntryForm') updateEntryCalcUi();
        }
        break;
      }

      case 'confirm-ok': {
        var fn = pendingConfirm;
        pendingConfirm = null;
        if (typeof fn === 'function') fn();
        break;
      }
      case 'confirm-cancel': userCloseModal(); break;
      case 'modal-close': {
        if (el.classList.contains('modal-backdrop') && ev.target.closest('.modal')) break;
        userCloseModal();
        break;
      }
      default: break;
    }
  }

  function handleForm(form) {
    var kind = form.getAttribute('data-form');
    if (!kind) return;
    if (kind === 'supabase-login') { supabaseLogin(form); return; }
    if (kind === 'settings-general') {
      var fd = new FormData(form);
      store.settings.householdName = String(fd.get('householdName') || '우리 가계부').trim() || '우리 가계부';
      store.settings.monthStartDay = Math.min(28, Math.max(1, Number(fd.get('monthStartDay')) || 1));
      store.settings.weekStartDow = Math.min(6, Math.max(0, Number(fd.get('weekStartDow')) || 0));
      store.settings.currency = String(fd.get('currency') || 'KRW');
      store.settings.timezone = String(fd.get('timezone') || 'Asia/Seoul').trim() || 'Asia/Seoul';
      var subCurVal = String(fd.get('subCurrency') || '');
      store.settings.subCurrency = subCurVal;
      var exGen = settingsExtra();
      exGen.subCurrency = subCurVal;
      saveSettingsExtra();
      persist(); renderApp(); toast('기준정보를 저장했습니다', 'ok');
      return;
    }
    if (kind === 'tx') { saveTxnForm(form); return; }
    if (kind === 'todo') {
      var f1 = new FormData(form);
      var title = String(f1.get('title') || '').trim();
      if (!title) { showFormError(form, '할 일 내용을 입력해 주세요.'); return; }
      var id1 = form.getAttribute('data-id');
      var existing = id1 ? store.todos.filter(function (x) { return x.id === id1; })[0] : null;
      var obj = {
        title: title, dueDate: String(f1.get('dueDate') || '') || null, priority: Number(f1.get('priority')) || 2,
        bookId: String(f1.get('bookId') || '') || null, tags: splitTags(f1.get('tags')), memo: String(f1.get('memo') || '').trim()
      };
      if (existing) Object.assign(existing, obj);
      else {
        obj.id = uid('todo'); obj.done = false; obj.doneAt = null; obj.createdAt = new Date().toISOString();
        store.todos.push(obj);
      }
      persist(); closeModal(); renderApp(); toast(existing ? '할 일을 수정했습니다' : '할 일을 추가했습니다', 'ok');
      return;
    }
    if (kind === 'memo') {
      var f2 = new FormData(form);
      var id2 = form.getAttribute('data-id');
      var existing2 = id2 ? store.memos.filter(function (x) { return x.id === id2; })[0] : null;
      var mTitle2 = String(f2.get('title') || '').trim();
      var mBody2 = String(f2.get('body') || '');
      if (!mTitle2 && !mBody2.trim()) { showFormError(form, '제목이나 내용을 입력해 주세요.'); return; }
      var obj2 = {
        title: mTitle2, body: mBody2, pinned: !!f2.get('pinned'),
        bookId: String(f2.get('bookId') || '') || null, tags: splitTags(f2.get('tags'))
      };
      var mNow2 = new Date().toISOString();
      if (existing2) { Object.assign(existing2, obj2); existing2.updatedAt = mNow2; }
      else { obj2.id = uid('memo'); obj2.createdAt = mNow2; obj2.updatedAt = mNow2; store.memos.push(obj2); }
      persist();
      var mOrigin2 = memoEditorState ? memoEditorState.origin : 'app';
      memoEditorState = null;
      memoConfirmMode = null;
      renderApp();
      if (mOrigin2 === 'list' || byId('memoSheet')) openMemoSheet();
      else closeModal();
      toast(existing2 ? '메모를 저장했습니다' : '메모를 추가했습니다', 'ok');
      return;
    }
    if (kind === 'asset') {
      var f3 = new FormData(form);
      var name = String(f3.get('name') || '').trim();
      if (!name) { showFormError(form, '자산 이름을 입력해 주세요.'); return; }
      var id3 = form.getAttribute('data-id');
      var existing3 = id3 ? assetById(id3) : null;
      var obj3 = {
        name: name, type: String(f3.get('type') || 'bank_account'), institution: String(f3.get('institution') || '').trim(),
        accountMasked: String(f3.get('accountMasked') || '').trim(), initialBalance: Math.round(Number(f3.get('initialBalance')) || 0),
        memo: String(f3.get('memo') || '').trim()
      };
      if (existing3) Object.assign(existing3, obj3);
      else { obj3.id = uid('as'); obj3.sortOrder = store.assets.length + 1; store.assets.push(obj3); }
      persist(); closeModal(); renderApp(); toast(existing3 ? '자산을 수정했습니다' : '자산을 추가했습니다', 'ok');
      return;
    }
    if (kind === 'category') {
      var f4 = new FormData(form);
      var parent = String(f4.get('parent') || '').trim();
      var cname = String(f4.get('name') || '').trim();
      if (!parent || !cname) { showFormError(form, '대분류와 소분류를 모두 입력해 주세요.'); return; }
      var id4 = form.getAttribute('data-id');
      var existing4 = id4 ? catById(id4) : null;
      var dup = store.categories.filter(function (c) { return (!existing4 || c.id !== existing4.id) && c.parent === parent && c.name === cname && (c.bookId || null) === (String(f4.get('bookId') || '') || null); })[0];
      if (dup) { showFormError(form, '같은 이름의 분류가 이미 있습니다.'); return; }
      var kindVal4 = String(f4.get('kind') || 'expense');
      // 저축 대분류('저축') 아래 분류는 항상 저축(kind='transfer', is_savings_or_insurance=true)으로 저장한다.
      var parentIsSav4 = (parent === SAVINGS_PARENT || kindVal4 === 'transfer');
      if (parentIsSav4) kindVal4 = 'transfer';
      var obj4 = {
        parent: parent, name: cname, kind: kindVal4, savings: parentIsSav4 ? true : (existing4 ? !!existing4.savings : false),
        bookId: String(f4.get('bookId') || '') || null
      };
      if (existing4) Object.assign(existing4, obj4);
      else {
        obj4.id = uid('cat');
        obj4.sortOrder = nextCategorySortOrder(parent); obj4.active = true; store.categories.push(obj4);
      }
      persist(); closeModal(); renderApp(); toast(existing4 ? '분류를 수정했습니다' : (form.getAttribute('data-preset-parent') ? '‘' + parent + '’에 소분류 “' + cname + '”를 추가했습니다' : '분류를 추가했습니다'), 'ok');
      return;
    }
    if (kind === 'welfare') {
      var wfCid = form.getAttribute('data-card-id');
      var wfc = wfCid ? cardById(wfCid) : null;
      if (!wfc) { showFormError(form, '카드를 찾을 수 없습니다.'); return; }
      var fw = new FormData(form);
      var wfEnabled = !!fw.get('enabled');
      var wfLim = Math.max(0, Math.round(Number(fw.get('annualLimit')) || 0));
      var wfRm = Math.min(12, Math.max(1, Math.round(Number(fw.get('resetMonth')) || 1)));
      var wfBdRaw = String(fw.get('baselineDate') || '').trim();
      if (wfBdRaw && !/^\d{4}-\d{2}-\d{2}$/.test(wfBdRaw)) { showFormError(form, '기준일은 YYYY-MM-DD 형식으로 입력해 주세요.'); return; }
      if (wfEnabled && wfLim <= 0) { showFormError(form, '연간 한도를 1원 이상 입력해 주세요.'); return; }
      var wfUsed = Math.max(0, Math.round(Number(fw.get('baselineUsed')) || 0));
      var wfMap = welfareCardsMap();
      wfMap[wfc.id] = {
        enabled: wfEnabled, annualLimit: wfLim, resetMonth: wfRm,
        baselineYear: wfBdRaw ? Number(wfBdRaw.slice(0, 4)) : null, baselineDate: wfBdRaw || null, baselineUsed: wfBdRaw ? wfUsed : 0
      };
      saveSettingsExtra(); persist(); closeModal(); renderApp();
      toast(wfEnabled ? (wfc.name + ' 복지카드 설정을 저장했습니다') : (wfc.name + ' 복지카드 표시를 해제했습니다'), 'ok');
      return;
    }
    if (kind === 'card') {
      var f5 = new FormData(form);
      var cardName = String(f5.get('name') || '').trim();
      if (!cardName) { showFormError(form, '카드 이름을 입력해 주세요.'); return; }
      var id5 = form.getAttribute('data-id');
      var existing5 = id5 ? cardById(id5) : null;
      var dup5 = store.cards.filter(function (c) { return (!existing5 || c.id !== existing5.id) && c.name === cardName; })[0];
      if (dup5) { showFormError(form, '같은 이름의 카드가 이미 있습니다.'); return; }
      var last4 = String(f5.get('last4') || '').trim();
      if (last4 && !/^\d{4}$/.test(last4)) { showFormError(form, '끝 4자리는 숫자 4자리(또는 비움)로 입력해 주세요.'); return; }
      var num = function (v, d) { var n = Number(v); return isFinite(n) && n > 0 ? Math.round(n) : d; };
      var obj5 = {
        name: cardName, issuer: String(f5.get('issuer') || '기타'), type: String(f5.get('type') || 'credit'), last4: last4 || null,
        defaultBookId: String(f5.get('defaultBookId') || '') || null, monthlyTarget: Math.max(0, Math.round(Number(f5.get('monthlyTarget')) || 0)),
        perfStartDay: Math.min(31, Math.max(1, num(f5.get('perfStartDay'), 1))), paymentDay: f5.get('paymentDay') ? Math.min(31, Math.max(1, Number(f5.get('paymentDay')))) : null,
        instant: !!f5.get('instant'), settlementAssetId: String(f5.get('settlementAssetId') || '') || null,
        settlementDay: f5.get('settlementDay') ? Math.min(31, Math.max(1, Number(f5.get('settlementDay')))) : null,
        color: String(f5.get('color') || '#334155'), memo: String(f5.get('memo') || '').trim(), active: true
      };
      if (existing5) Object.assign(existing5, obj5);
      else { obj5.id = uid('cd'); obj5.sortOrder = store.cards.length + 1; store.cards.push(obj5); }
      persist(); closeModal(); renderApp(); toast(existing5 ? '카드를 수정했습니다' : '카드를 추가했습니다', 'ok');
      return;
    }
    if (kind === 'recurring') {
      var f6 = new FormData(form);
      var rname = String(f6.get('name') || '').trim();
      var ramt = parseAmountValue(f6.get('amount'));
      if (!rname || !ramt || ramt <= 0) { showFormError(form, '이름과 0보다 큰 금액을 입력해 주세요.'); return; }
      var normMonth = function (v, fallback) {
        var s = String(v || '').trim();
        if (!/^\d{4}-\d{2}$/.test(s)) s = fallback || monthKeyOf(new Date());
        return s;
      };
      var startMkV = normMonth(f6.get('startMonth'), monthKeyOf(new Date()));
      var endMkV = String(f6.get('endMonth') || '').trim();
      if (endMkV && !/^\d{4}-\d{2}$/.test(endMkV)) endMkV = '';
      if (endMkV && monthIndexOf(endMkV) < monthIndexOf(startMkV)) { showFormError(form, '종료 월은 시작 월과 같거나 이후여야 합니다.'); return; }
      var rkind = String(f6.get('kind') || 'expense');
      if (['expense', 'income', 'transfer'].indexOf(rkind) < 0) rkind = 'expense';
      var rToAsset = String(f6.get('toAssetId') || '') || null;
      // 저축은 도착 계좌가 선택 사항 — 둘 다 골라 같을 때만 막는다.
      if (rkind !== 'transfer') rToAsset = null;
      if (rToAsset) {
        var rAsset = String(f6.get('assetId') || '') || null;
        if (rAsset && rAsset === rToAsset) { showFormError(form, '출금 계좌와 도착 계좌가 같습니다.'); return; }
      }
      var rCatId = String(f6.get('categoryId') || '') || null;
      if (rCatId) {
        var rCatObj = catById(rCatId);
        if (rkind === 'transfer') { if (!isSavingsCategory(rCatObj)) rCatId = null; }
        else if (rCatObj && rCatObj.kind === 'transfer') rCatId = null;
      }
      var id6 = form.getAttribute('data-id');
      var existing6 = id6 ? store.recurring.filter(function (x) { return x.id === id6; })[0] : null;
      var obj6 = {
        bookId: String(f6.get('bookId') || BOOK_FIXED), name: rname, kind: rkind, amount: ramt,
        categoryId: rCatId,
        assetId: String(f6.get('assetId') || '') || null, toAssetId: rToAsset,
        cardId: rkind === 'expense' ? (String(f6.get('cardId') || '') || null) : null,
        dayOfMonth: Math.min(31, Math.max(1, Number(f6.get('dayOfMonth')) || 1)),
        intervalMonths: Math.min(24, Math.max(1, Math.round(Number(f6.get('intervalMonths')) || 1))),
        startMonth: startMkV + '-01', endMonth: endMkV ? endMkV + '-01' : null, autoPost: !!f6.get('autoPost'),
        tags: splitTags(f6.get('tags')), memo: String(f6.get('memo') || '').trim(), active: !!f6.get('active')
      };
      if (existing6) { Object.assign(existing6, obj6); }
      else { obj6.id = uid('rec'); store.recurring.push(obj6); }
      // 추가·수정한 규칙이 현재 유형/상태 필터에 가려지지 않도록 전체 보기로 전환
      ui.recKind = 'all'; ui.recStatus = 'all';
      persist(); closeModal(); renderApp(); toast(existing6 ? '고정 금액을 수정했습니다' : '고정 금액을 추가했습니다', 'ok');
      // 저장한 규칙이 자동 반영 대상이면 지금 바로 반영(이번 달 등)
      triggerAutoPostRecurring(ui.month, 'rule-save');
      return;
    }
    if (kind === 'sms-unified') {
      var f7u = new FormData(form);
      var uKws = smsParseKeywords(f7u.get('keyword'));
      var urep = String(f7u.get('replacement') || '').trim();
      var ubook = String(f7u.get('bookId') || '').trim();
      var ucat = String(f7u.get('categoryId') || '').trim();
      var uactive = !!f7u.get('active');
      if (!uKws.length) { showFormError(form, '키워드를 입력해 주세요.'); return; }
      if (!urep && !ubook && !ucat) { showFormError(form, '제목 치환 · 가계부 이동 · 분류 자동 지정 중 하나 이상을 입력해 주세요.'); return; }
      var uBookObj = ubook ? bookById(ubook) : null;
      if (ubook && !uBookObj) { showFormError(form, '가계부를 다시 선택해 주세요.'); return; }
      var uCatObj = ucat ? catById(ucat) : null;
      if (ucat && !uCatObj) { showFormError(form, '분류를 다시 선택해 주세요.'); return; }
      var uUid = form.getAttribute('data-uid') || '';
      var uGroups = smsUnifiedGroups();
      var ug = null;
      for (var ugi = 0; ugi < uGroups.length; ugi++) { if (uGroups[ugi].uid === uUid) { ug = uGroups[ugi]; break; } }
      var uIsNew = !ug;
      var exU = settingsExtra();
      var uOldReps = ug ? (ug.replaceRules && ug.replaceRules.length ? ug.replaceRules : (ug.replaceRule ? [ug.replaceRule] : [])) : [];
      var uOldRoutes = ug ? (ug.routeRules && ug.routeRules.length ? ug.routeRules : (ug.route ? [ug.route] : [])) : [];
      var uOldCats = ug ? (ug.catRules && ug.catRules.length ? ug.catRules : (ug.catRule ? [ug.catRule] : [])) : [];
      // 기존 치환 규칙의 매치 방식·치환 대상은 유지하고, 새 규칙은 가맹점/제목(merchant)에 적용한다.
      var uTargetField = ug && ug.replaceRule ? (ug.replaceRule.targetField || 'raw') : 'merchant';
      var uMatchMode = ug && ug.replaceRule ? (ug.replaceRule.matchMode || 'contains') : 'contains';
      var uOldPattern = ug && ug.replaceRule ? String(ug.replaceRule.pattern || '').trim() : '';
      // 정규식 치환은 키워드 하나·패턴 그대로일 때만 유지(다중 키워드·키워드 변경 시 포함(contains)으로 전환)
      if (uMatchMode === 'regex' && (uKws.length > 1 || uOldPattern !== uKws[0])) uMatchMode = 'contains';
      var uMaxP = 0;
      uGroups.forEach(function (x) { uMaxP = Math.max(uMaxP, Number(x.primaryPriority) || 0); });
      var uGroupId = ug && ug.groupId ? ug.groupId : '';
      if (uKws.length > 1 && !uGroupId) uGroupId = uid('sgrp');
      // 1) 제목 치환 (ledger_sms_rules · rule_type='replace') — 키워드별 행으로 펼쳐 저장
      var uRepOut = [];
      if (urep) {
        for (var uri = 0; uri < uKws.length; uri++) {
          var urk = uKws[uri];
          var uRr = uOldReps[uri];
          if (uRr) {
            uRr.pattern = urk; uRr.replacement = urep; uRr.matchMode = uMatchMode; uRr.targetField = uTargetField; uRr.active = uactive;
            if (!uRr.name) uRr.name = (urk + ' → ' + urep).slice(0, 80);
            uRepOut.push(uRr);
          } else {
            var uNewR = { id: uid('sms'), name: (urk + ' → ' + urep).slice(0, 80), ruleType: 'replace', matchMode: uMatchMode, pattern: urk, replacement: urep, targetField: uTargetField, priority: uMaxP + 10, active: uactive, note: '' };
            store.smsRules.push(uNewR);
            uRepOut.push(uNewR);
          }
        }
      }
      var uDropRep = {};
      uOldReps.forEach(function (x) { if (uRepOut.indexOf(x) < 0) uDropRep[String(x.id)] = true; });
      if (Object.keys(uDropRep).length) store.smsRules = store.smsRules.filter(function (x) { return !uDropRep[String(x.id)]; });
      // 2) 가계부 이동 (ledger_settings.extra.smsRoutes) — 키워드별 행으로 펼쳐 저장
      var uRouteOut = [];
      if (ubook) {
        var uRouteKws = [], uRouteSeen = {};
        uKws.forEach(function (k) {
          var ek = smsEffectiveMatchKeyword(k, urep, uTargetField);
          var n = smsNormKeyword(ek);
          if (!n || uRouteSeen[n]) return;
          uRouteSeen[n] = true; uRouteKws.push(ek);
        });
        for (var urti = 0; urti < uRouteKws.length; urti++) {
          var uRt = uOldRoutes[urti];
          if (uRt) {
            uRt.keyword = uRouteKws[urti]; uRt.bookId = ubook; uRt.active = uactive;
            if (uRt.is_active != null) delete uRt.is_active;
            delete uRt.book_id; delete uRt.book_name; delete uRt.bookName;
            uRouteOut.push(uRt);
          } else {
            var uNewRt = { id: uid('route'), keyword: uRouteKws[urti], bookId: ubook, priority: uMaxP + 10, active: uactive };
            smsRoutes().push(uNewRt);
            uRouteOut.push(uNewRt);
          }
        }
      }
      var uDropRoute = {};
      uOldRoutes.forEach(function (x) { if (uRouteOut.indexOf(x) < 0) uDropRoute[String(x.id)] = true; });
      if (Object.keys(uDropRoute).length) exU.smsRoutes = smsRoutes().filter(function (x) { return !uDropRoute[String(x.id)]; });
      // 3) 분류 자동 지정 (ledger_settings.extra.smsCategoryRules) — 키워드별 행으로 펼쳐 저장
      var uCatOut = [];
      if (ucat) {
        var uCatTxt = uCatObj.parent + ' · ' + uCatObj.name;
        var uCatKws = [], uCatSeen = {};
        uKws.forEach(function (k) {
          var ekCat = smsEffectiveMatchKeyword(k, urep, uTargetField);
          var nCat = smsNormKeyword(ekCat);
          if (!nCat || uCatSeen[nCat]) return;
          uCatSeen[nCat] = true; uCatKws.push(ekCat);
        });
        for (var ucti = 0; ucti < uCatKws.length; ucti++) {
          var uCt = uOldCats[ucti];
          if (uCt) {
            uCt.keyword = uCatKws[ucti]; uCt.categoryId = ucat; uCt.categoryName = uCatTxt; uCt.active = uactive;
            if (uCt.is_active != null) delete uCt.is_active;
            delete uCt.category_id; delete uCt.category_name;
            uCatOut.push(uCt);
          } else {
            var uNewCt = { id: uid('scat'), keyword: uCatKws[ucti], categoryId: ucat, categoryName: uCatTxt, priority: uMaxP + 10, active: uactive };
            smsCategoryRules().push(uNewCt);
            uCatOut.push(uNewCt);
          }
        }
      }
      var uDropCat = {};
      uOldCats.forEach(function (x) { if (uCatOut.indexOf(x) < 0) uDropCat[String(x.id)] = true; });
      if (Object.keys(uDropCat).length) exU.smsCategoryRules = smsCategoryRules().filter(function (x) { return !uDropCat[String(x.id)]; });
      // 4) 다중 키워드 그룹 연결표(extra.smsRuleGroups) 갱신 — 키워드가 2개 이상일 때만 저장하고, 1개면 기존 단일 규칙으로 되돌린다.
      var uMeta = smsRuleGroupsMeta().filter(function (m) {
        if (!m) return false;
        if (uGroupId && String(m.id) === String(uGroupId)) return false;
        if (ug && ug.groupId && String(m.id) === String(ug.groupId)) return false;
        return true;
      });
      if (uKws.length > 1) {
        uMeta.push({
          id: uGroupId, keywords: uKws.slice(),
          replaceIds: uRepOut.map(function (x) { return String(x.id); }),
          routeIds: uRouteOut.map(function (x) { return String(x.id); }),
          catIds: uCatOut.map(function (x) { return String(x.id); })
        });
      }
      exU.smsRuleGroups = uMeta;
      // 5) 통합 순서 기준으로 각 규칙(펼쳐진 행 포함) priority·배열 순서 정규화 (새 규칙은 priority 가 가장 커서 맨 뒤에 붙는다)
      smsApplyUnifiedOrder(smsUnifiedGroups());
      saveSettingsExtra(); persist(); closeModal(); renderApp();
      toast(uIsNew ? '문자 자동화 규칙을 추가했습니다' : '문자 자동화 규칙을 수정했습니다', 'ok');
      return;
    }
    if (kind === 'sms-rule') {
      var f7 = new FormData(form);
      var pattern = String(f7.get('pattern') || '').trim();
      if (!pattern) { showFormError(form, '패턴을 입력해 주세요.'); return; }
      var matchMode = String(f7.get('matchMode') || 'contains');
      if (matchMode === 'regex') {
        try { new RegExp(pattern); } catch (e) { showFormError(form, '정규식이 올바르지 않습니다: ' + e); return; }
      }
      var id7 = form.getAttribute('data-id');
      var existing7 = id7 ? store.smsRules.filter(function (x) { return x.id === id7; })[0] : null;
      var obj7 = {
        name: String(f7.get('name') || '').trim(), ruleType: 'exclude', matchMode: matchMode,
        pattern: pattern, replacement: '', targetField: 'raw',
        priority: Math.max(1, Number(f7.get('priority')) || 100), active: existing7 ? existing7.active !== false : true, note: String(f7.get('note') || '').trim()
      };
      if (existing7) Object.assign(existing7, obj7);
      else { obj7.id = uid('sms'); store.smsRules.push(obj7); }
      persist(); closeModal(); renderApp(); toast(existing7 ? '제외 규칙을 수정했습니다' : '제외 규칙을 추가했습니다', 'ok');
      return;
    }
    if (kind === 'budget') {
      var f8 = new FormData(form);
      var amount = Math.round(Number(f8.get('amount')) || 0);
      if (!amount || amount < 0) { showFormError(form, '금액을 입력해 주세요.'); return; }
      var id8 = form.getAttribute('data-id');
      var existing8 = id8 ? store.budgets.filter(function (x) { return x.id === id8; })[0] : null;
      var bookId8 = String(f8.get('bookId') || '');
      if (!bookId8 || isAllBooks(bookId8) || !store.books.some(function (b) { return b.id === bookId8; })) bookId8 = BOOK_SOEUN;
      var catId8 = existing8 && !existing8.categoryId ? null : (String(f8.get('categoryId') || '') || null);
      // 중복 범위 검사
      var dup8 = store.budgets.filter(function (b) {
        return (!existing8 || b.id !== existing8.id) && b.bookId === bookId8 && b.month === ui.month && (b.categoryId || null) === (catId8 || null);
      })[0];
      if (dup8) {
        dup8.amount = amount; // 같은 범위면 금액 업데이트
        persist(); closeModal(); renderApp(); toast('기존 예산 금액을 갱신했습니다', 'ok');
        return;
      }
      if (existing8) { existing8.amount = amount; existing8.categoryId = catId8; existing8.bookId = bookId8; }
      else store.budgets.push({ id: uid('bud'), bookId: bookId8, categoryId: catId8, month: ui.month, amount: amount });
      persist(); closeModal(); renderApp(); toast('예산을 저장했습니다', 'ok');
      return;
    }
    if (kind === 'tag-rename') {
      var oldTag = form.getAttribute('data-old');
      var newTag = String(new FormData(form).get('newTag') || '').trim().replace(/^#/, '');
      if (!newTag) { showFormError(form, '새 태그 이름을 입력해 주세요.'); return; }
      if (newTag === oldTag) { closeModal(); return; }
      applyTagBulk(oldTag, newTag);
      closeModal(); renderApp(); toast('태그 이름을 바꿨습니다', 'ok');
      return;
    }
    if (kind === 'tag-group') {
      var gFd = new FormData(form);
      var gName = String(gFd.get('name') || '').trim();
      if (!gName) { showFormError(form, '그룹 이름을 입력해 주세요.'); return; }
      var gScope = normBookScope(gFd.get('bookId'));
      var gid0 = form.getAttribute('data-id');
      var cfgG = tagReportsConfig();
      if (gid0) {
        var gEdit = cfgG.groups.filter(function (x) { return x.id === gid0; })[0];
        if (gEdit) {
          gEdit.name = gName; gEdit.bookId = gScope;
          // 그룹이 특정 가계부 전용이 되면 속한 리포트의 개별 스코프는 그룹 설정을 따르도록 정리
          if (gScope) (gEdit.reports || []).forEach(function (rp) { if (rp.bookId && rp.bookId !== gScope) rp.bookId = ''; });
        }
      } else {
        var maxOrd = cfgG.groups.reduce(function (m, x) { return Math.max(m, Number(x.order) || 0); }, 0);
        cfgG.groups.push({ id: uid('tg'), name: gName, order: maxOrd + 1, bookId: gScope, reports: [] });
      }
      saveSettingsExtra(); persist(); closeModal(); renderApp();
      toast(gid0 ? '그룹을 수정했습니다' : '보고서 그룹을 추가했습니다', 'ok');
      return;
    }
    if (kind === 'tag-report') {
      var rf = new FormData(form);
      var rpName = String(rf.get('name') || '').trim();
      if (!rpName) { showFormError(form, '리포트 이름을 입력해 주세요.'); return; }
      var grpId = form.getAttribute('data-group');
      var rpId = form.getAttribute('data-id');
      var cfgR = tagReportsConfig();
      var grp = cfgR.groups.filter(function (x) { return x.id === grpId; })[0];
      if (!grp) { showFormError(form, '그룹을 찾을 수 없습니다.'); return; }
      var catFilterVal = String(rf.get('categoryFilter') || '');
      var catGroup = '', catId = '', catName = '';
      if (catFilterVal.indexOf('g:') === 0) {
        catGroup = catFilterVal.slice(2);
      } else if (catFilterVal.indexOf('c:') === 0) {
        catId = catFilterVal.slice(2);
        var cSel = catById(catId);
        if (cSel) { catGroup = cSel.parent || ''; catName = (cSel.parent || '미분류') + ' · ' + cSel.name; }
        else if (rpId) {
          var rpPrev = (grp.reports || []).filter(function (x) { return x.id === rpId; })[0];
          if (rpPrev && rpPrev.categoryId === catId) { catGroup = rpPrev.categoryGroup || ''; catName = rpPrev.categoryName || ''; }
        }
      }
      var objR = {
        name: rpName, metric: String(rf.get('metric') || 'tag_total'),
        period: String(rf.get('period') || 'month'), tags: splitTags(rf.get('tags')),
        excludeCardTag: !!rf.get('excludeCardTag'),
        categoryGroup: catGroup, categoryId: catId, categoryName: catName,
        bookId: bookScopeOf(grp) ? '' : normBookScope(rf.get('bookId'))
      };
      if (rpId) {
        var rpEdit = (grp.reports || []).filter(function (x) { return x.id === rpId; })[0];
        if (rpEdit) Object.assign(rpEdit, objR);
      } else {
        objR.id = uid('tr');
        grp.reports = grp.reports || [];
        grp.reports.push(objR);
      }
      // 저장한 지표의 유형 탭으로 자동 전환 — 다른 탭에 저장해도 방금 추가/수정한 리포트가 즉시 보인다.
      ui.tagReportTab = tagReportTabOf(objR);
      ui.catTrendDrill = null;
      // 방금 추가/수정한 리포트 카드로 캐러셀 포커스
      ui.reportCarouselFocus = { groupId: grpId, reportId: rpId || objR.id };
      saveSettingsExtra(); persist(); closeModal(); renderApp();
      toast(rpId ? '리포트를 수정했습니다' : '보고서를 추가했습니다', 'ok');
      return;
    }
    if (kind === 'tag-add') {
      var tf = new FormData(form);
      var tname = String(tf.get('name') || '').trim().replace(/^#/, '');
      if (!tname) { showFormError(form, '태그 이름을 입력해 주세요.'); return; }
      var tm = tagMetaOf(tname);
      tm.color = String(tf.get('color') || TAG_PALETTE[0]);
      if (tf.get('favorite')) {
        tm.favorite = true;
        if (tm.order == null) {
          var ords2 = Object.keys(tagMeta()).map(function (k) { return Number(tagMeta()[k].order) || 0; });
          tm.order = (ords2.length ? Math.max.apply(null, ords2) : 0) + 1;
        }
      }
      saveSettingsExtra(); persist(); closeModal(); renderApp(); toast('태그 “' + tname + '”를 추가했습니다', 'ok');
      return;
    }
    if (kind === 'tag-bulk') {
      var bf = new FormData(form);
      var fromTagB = String(bf.get('fromTag') || '').trim();
      var toTagB = String(bf.get('toTag') || '').trim().replace(/^#/, '');
      if (!fromTagB) { toast('치환할 태그를 선택해 주세요', 'err'); return; }
      if (!toTagB) { toast('새 태그명을 입력해 주세요', 'err'); return; }
      if (fromTagB === toTagB) { toast('치환할 태그와 새 태그명이 같습니다', 'err'); return; }
      var affectedB = store.transactions.filter(function (t) { return (t.tags || []).indexOf(fromTagB) >= 0; }).length;
      var extraB = (store.todos || []).concat(store.memos || []).filter(function (x) { return (x.tags || []).indexOf(fromTagB) >= 0; }).length;
      confirmDialog('태그 일괄 조정', '<b>#' + esc(fromTagB) + '</b> → <b>#' + esc(toTagB) + '</b><br>영향 받는 거래 <b>' + affectedB + '건</b>' + (extraB ? ' · 할일/메모 ' + extraB + '건' : '') + '을 일괄 변경합니다.' + (isSupabaseSession() ? '<br><span class="muted">실제 DB ledger_transactions 영향 행을 일괄 upsert로 업데이트합니다.</span>' : ''), '일괄 치환', function () {
        var resB = applyTagBulk(fromTagB, toTagB);
        closeModal(); renderApp();
        toast('태그를 일괄 변경했습니다 · 거래 ' + resB.txns + '건' + (resB.other ? ' · 할일/메모 ' + resB.other + '건' : ''), 'ok');
      }, false);
      return;
    }
    if (kind === 'select-bulk-cat') {
      var scF = new FormData(form);
      var newCat = String(scF.get('categoryId') || '') || null;
      var idsC = ui.select.ids.slice();
      var nC = 0;
      store.transactions.forEach(function (t) {
        if (idsC.indexOf(t.id) < 0) return;
        t.categoryId = newCat; nC += 1;
      });
      persist(); resetSelection(); closeModal(); renderApp();
      toast(nC + '건의 분류를 ' + (newCat ? catLabel(newCat) : '분류 없음') + '(으)로 변경했습니다', 'ok');
      return;
    }
    if (kind === 'select-bulk-tag') {
      var sbF = new FormData(form);
      var modeT = String(sbF.get('mode') || 'add');
      var tagsIn = splitTags(sbF.get('tags'));
      if (!tagsIn.length) { showFormError(form, '태그를 입력해 주세요.'); return; }
      var idsT = ui.select.ids.slice();
      var nT = 0;
      store.transactions.forEach(function (t) {
        if (idsT.indexOf(t.id) < 0) return;
        var cur = (t.tags || []).slice();
        if (modeT === 'replace') cur = tagsIn.slice();
        else if (modeT === 'remove') cur = cur.filter(function (x) { return tagsIn.indexOf(x) < 0; });
        else tagsIn.forEach(function (x) { if (cur.indexOf(x) < 0) cur.push(x); });
        t.tags = cur; nT += 1;
      });
      persist(); resetSelection(); closeModal(); renderApp();
      toast(nT + '건의 태그를 일괄 변경했습니다', 'ok');
      return;
    }
    if (kind === 'select-bulk-copy' || kind === 'select-bulk-move') {
      var isMoveF = kind === 'select-bulk-move';
      var listF = bulkSelectedTxns();
      if (!listF.length) { showFormError(form, (isMoveF ? '이동할' : '복사할') + ' 내역이 없습니다. 다시 선택해 주세요.'); return; }
      var bmF = new FormData(form);
      var bmBook = String(bmF.get('bookId') || '');
      if (!bmBook || !store.books.some(function (b) { return b.id === bmBook; })) { showFormError(form, '대상 가계부를 선택해 주세요.'); return; }
      var bmMode = String(bmF.get('dateMode') || 'keep') === 'set' ? 'set' : 'keep';
      var bmDate = String(bmF.get('dateInput') || '').trim();
      if (bmMode === 'set' && !/^\d{4}-\d{2}-\d{2}$/.test(bmDate)) { showFormError(form, '대상 날짜를 선택해 주세요.'); return; }
      var bmN = listF.length;
      if (isMoveF) {
        var bookMoved = false, dateMoved = false;
        listF.forEach(function (t) {
          if (t.bookId !== bmBook) bookMoved = true;
          var nd = bmMode === 'set' ? bmDate : t.date;
          if (nd !== t.date) dateMoved = true;
          t.bookId = bmBook;
          t.date = nd;
        });
        persist(); resetSelection(); closeModal(); renderApp();
        var destM = '';
        if (bookMoved) destM = bookName(bmBook) + (dateMoved ? ' ' + bmDate : '');
        else if (dateMoved) destM = bmDate;
        var msgM;
        if (!destM) msgM = bmN + '건을 그대로 두었습니다';
        else {
          msgM = bmN + '건을 ' + destM + '로 이동했습니다';
          if (bookMoved) msgM += ' · 현재 가계부 목록에서 빠졌습니다';
        }
        toast(msgM, 'ok');
      } else {
        var ctMapCp = cardTextMap();
        listF.forEach(function (t) {
          var cp2 = copyTxnObject(t, { bookId: bmBook, date: bmMode === 'set' ? bmDate : t.date });
          if (cp2.cardText) ctMapCp[cp2.id] = cp2.cardText;
          store.transactions.push(cp2);
        });
        saveSettingsExtra();
        persist(); resetSelection(); closeModal(); renderApp();
        toast(bmN + '건을 ' + bookName(bmBook) + (bmMode === 'set' ? ' · ' + bmDate : '') + '에 복사했습니다', 'ok');
      }
      return;
    }
  }

  // ---- 전역 이벤트 위임 -----------------------------------------------------
  function bindEvents() {
    document.addEventListener('click', function (ev) {
      // 열린 스와이프 행 바깥 클릭 시 닫기
      var tEl = ev.target;
      if (!(tEl.closest && tEl.closest('.tx-swipe'))) {
        var opens = document.querySelectorAll('.tx-swipe.open');
        for (var oi = 0; oi < opens.length; oi++) opens[oi].classList.remove('open');
      }
      // 금액 입력칸 탭 → 수정/고정금액 모달 커스텀 계산기 / 카드 입력칸 탭 → 2단 팝업
      if (tEl && tEl.matches && tEl.matches('.tx-amount-input')) {
        if (tEl.closest('#recForm')) openRecCalc(); else openTxEditCalc();
        return;
      }
      var el = ev.target.closest ? ev.target.closest('[data-action]') : null;
      if (!el) return;
      var action = el.getAttribute('data-action');
      if (!action) return;
      if (action !== 'modal-close' && el.tagName === 'BUTTON') ev.preventDefault();
      try { handleAction(action, el, ev); }
      catch (err) { console.error(err); toast('오류: ' + (err && err.message ? err.message : err), 'err'); }
    });

    document.addEventListener('submit', function (ev) {
      var form = ev.target.closest ? ev.target.closest('form[data-form]') : null;
      if (!form) return;
      ev.preventDefault();
      try { handleForm(form); }
      catch (err) { console.error(err); showFormError(form, '처리 중 오류: ' + (err && err.message ? err.message : err)); }
    });

    document.addEventListener('change', function (ev) {
      var el = ev.target;
      if (el.dataset && el.dataset.filter === 'daily-date') {
        if (el.value) { ui.dailyDate = el.value; renderApp(); }
        return;
      }
      if (el.name === 'dateMode' && el.closest && el.closest('form[data-form="select-bulk-copy"], form[data-form="select-bulk-move"]')) {
        var bmf = el.closest('form');
        var bmd = bmf ? bmf.querySelector('input[name="dateInput"]') : null;
        if (bmd) bmd.disabled = el.value !== 'set';
        return;
      }
      if (el.dataset && el.dataset.filter === 'json-restore') {
        var jf = el.files && el.files[0];
        if (jf) {
          var jreader = new FileReader();
          jreader.onload = function (jev) {
            var obj = null;
            try { obj = JSON.parse(String(jev.target.result || '')); } catch (e) { toast('JSON 파일을 읽지 못했습니다', 'err'); return; }
            if (!obj || !Array.isArray(obj.transactions) || !Array.isArray(obj.books) || !Array.isArray(obj.categories)) { toast('백업 파일 형식이 올바르지 않습니다', 'err'); return; }
            confirmDialog('JSON 백업 복원', '백업 파일의 거래 <b>' + obj.transactions.length + '건</b>으로 현재 데이터를 덮어쓸까요?' + (isSupabaseSession() ? ' 실제 DB에서도 반영됩니다.' : ''), '복원', function () {
              applyJsonRestore(obj); closeModal(); renderApp(); toast('JSON 백업을 복원했습니다', 'ok');
            }, true);
          };
          jreader.readAsText(jf);
        }
        el.value = '';
        return;
      }
      if (el.dataset && el.dataset.search != null) {
        ui.search[el.dataset.search] = el.value;
        renderSearchResults();
        return;
      }
      if (el.dataset && el.dataset.importToggle != null) {
        var idx = Number(el.dataset.importToggle);
        if (importPreview && importPreview.rows[idx]) {
          importPreview.rows[idx].userInclude = el.checked;
          reclassifyImport();
          renderImportPreview();
        }
        return;
      }
      if (el.id === 'impAutoCreate' || el.id === 'impKeepDup' || el.id === 'impDefaultBook') {
        if (importPreview) { reclassifyImport(); renderImportPreview(); }
        return;
      }
      if (el.id === 'bookSelect') {
        ui.bookId = el.value;
        saveUiBook(ui.bookId);
        ui.cardBoardFilter = 'all';
        resetSelection();
        ui.statsDrill = null;
        renderApp();
        triggerAutoPostRecurring(ui.month, 'book');
        return;
      }
      if (el.closest && el.closest('#txEntryForm')) {
        if (txEntry) txEntry.extraTouched = true;
        var ef = el.closest('#txEntryForm');
        if (el.name === 'categoryId' || el.name === 'tags') updateFavActive(ef);
        return;
      }
      if (el.closest && el.closest('form[data-form="tx"]')) {
        var form = el.closest('form[data-form="tx"]');
        if (el.name === 'cardId') syncTxnForm(form);
        if (el.name === 'bookId') syncTxFieldLabels(form);
      }
    });

    document.addEventListener('input', function (ev) {
      var el = ev.target;
      if (el.id === 'resetAllInput') {
        var rb = byId('resetAllStep2Btn');
        if (rb) rb.disabled = String(el.value || '').trim() !== '초기화';
      }
      if (el.dataset && el.dataset.search != null) {
        ui.search[el.dataset.search] = el.value;
        renderSearchResults();
      }
      if (el.closest && el.closest('form[data-form="sms-rule"]') && el.name === 'ruleType') {
        var sf = el.closest('form[data-form="sms-rule"]');
        var tf = sf.querySelector('select[name="targetField"]');
        // 치환(제목 변환)을 고르면 대상 기본값을 가맹점/제목(merchant)으로 맞춰 준다
        if (tf && el.value === 'replace' && tf.value === 'raw') tf.value = 'merchant';
      }
      if (el.closest && el.closest('form[data-form="welfare"]') && (el.name === 'baselineUsed' || el.name === 'baselineRemaining' || el.name === 'annualLimit')) {
        syncWelfareModalFields(el.closest('form[data-form="welfare"]'), el.name);
      }
      if (el.closest && el.closest('form[data-form="tx"]') && el.name === 'cardName') {
        syncCardNameInput(el.closest('form[data-form="tx"]'));
      }
      if (el.classList && el.classList.contains('tx-amount-input')) {
        var rawA = normalizeCalcExprInput(el.value);
        var fA = el.closest('form');
        if (txEditCalc && fA && fA.id === 'txEditForm') {
          txEditCalc.expr = rawA; txEditCalc.resultShown = false; txEditCalc.confirmed = false;
          updateTxEditCalcUi();
        }
        if (recCalc && fA && fA.id === 'recForm') {
          recCalc.expr = rawA; recCalc.resultShown = false; recCalc.confirmed = false;
          updateRecCalcUi();
        }
      }
      if (el.closest && el.closest('#txEntryForm')) {
        if (txEntry) txEntry.extraTouched = true;
        if (el.name === 'tags') updateFavActive(el.closest('#txEntryForm'));
        if (el.classList && el.classList.contains('entry-amount-native') && txEntry) {
          var rawN = normalizeCalcExprInput(el.value);
          txEntry.expr = rawN;
          txEntry.resultShown = false;
          txEntry.amountConfirmed = false;
          updateEntryCalcUi();
          try { el.setSelectionRange(el.value.length, el.value.length); } catch (e) { /* ignore */ }
        }
      }
    });

    document.addEventListener('focusin', function (ev) {
      var el = ev.target;
      if (!el || !el.closest) return;
      var em = el.closest('#txEntry');
      if (!em) return;
      if (el.matches && el.matches('.entry-input')) {
        em.classList.add('kp-hidden');
        if (txEntry) { txEntry.extraTouched = true; txEntry.osKeyboard = false; updateEntryCalcUi(); }
        setTimeout(function () { try { el.scrollIntoView({ block: 'center' }); } catch (e) {} }, 60);
      }
    });

    document.addEventListener('keydown', function (ev) {
      if (ev.key === 'Escape') {
        if (byId('txPickerBackdrop')) closeTxPicker();
        else if (byId('modalRoot').innerHTML) userCloseModal();
      }
      if (ev.key === 'Enter' && ev.target && ev.target.id === 'pickerDirectInput') {
        ev.preventDefault();
        var applyBtn = document.querySelector('#txPickerModal [data-action="picker-direct-apply"]');
        if (applyBtn) applyBtn.click();
        return;
      }
      if ((ev.key === 'Enter' || ev.key === ' ') && ev.target && ev.target.matches && ev.target.matches('.tx-item[data-action], .pick-card[data-action], .card-perf[data-action], .memo-panel-row[data-action]')) {
        ev.preventDefault();
        ev.target.click();
      }
      if ((ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') && ev.target && ev.target.closest) {
        var kbdTrack = ev.target.closest('.rc-track');
        if (kbdTrack) {
          ev.preventDefault();
          var kbdCar = kbdTrack.closest('.report-carousel');
          if (kbdCar) {
            var kbdN = kbdTrack.children.length;
            var kbdCur = (kbdCar.dataset.index != null) ? Number(kbdCar.dataset.index) : reportCarouselIndex(kbdTrack);
            if (!isFinite(kbdCur)) kbdCur = 0;
            kbdCur = Math.min(kbdN - 1, Math.max(0, kbdCur));
            goReportCarousel(kbdCar, kbdCur + (ev.key === 'ArrowRight' ? 1 : -1), true);
          }
        }
      }
    });

    // ---- 보고서 리포트 카드 가로 스와이프 캐러셀: 스크롤 위치 → 인디케이터 동기화(높이는 정지 후에만) ----
    document.addEventListener('scroll', function (ev) {
      var st = ev.target;
      if (st && st.classList && st.classList.contains('rc-track')) onReportCarouselScroll(st);
    }, true);

    // ---- 보고서 캐러셀 터치 상태 추적: 손가락이 닿아 있는 동안에는 트랙 높이를 바꾸지 않는다 ----
    var rcTouchTrack = null;
    document.addEventListener('touchstart', function (ev) {
      if (!ev.touches || ev.touches.length !== 1) return;
      var tr = ev.target && ev.target.closest ? ev.target.closest('.rc-track') : null;
      if (!tr) return;
      rcTouchTrack = tr;
      tr._rcTouching = true;
      tr._rcTargetIdx = null; // 사용자가 직접 만지면 진행 중이던 스무스 이동 목표를 해제
      tr._rcTargetDist = null;
    }, { passive: true });
    // 휠·포인터로 직접 스크롤/클릭할 때도 프로그램 목표를 해제
    function clearReportCarouselTarget(tr) {
      if (!tr) return;
      tr._rcTargetIdx = null; tr._rcTargetDist = null;
    }
    document.addEventListener('wheel', function (ev) {
      var tr = ev.target && ev.target.closest ? ev.target.closest('.rc-track') : null;
      if (tr) clearReportCarouselTarget(tr);
    }, { passive: true });
    document.addEventListener('pointerdown', function (ev) {
      var tr = ev.target && ev.target.closest ? ev.target.closest('.rc-track') : null;
      if (tr) clearReportCarouselTarget(tr);
    }, true);
    function finishReportCarouselTouch() {
      if (!rcTouchTrack) return;
      var tr = rcTouchTrack; rcTouchTrack = null;
      tr._rcTouching = false;
      if (tr._rcTargetIdx == null) scheduleReportCarouselSettle(tr, 160);
    }
    document.addEventListener('touchend', finishReportCarouselTouch, { passive: true });
    document.addEventListener('touchcancel', finishReportCarouselTouch, { passive: true });

    // ---- 보고서 캐러셀 안 내부 가로 스크롤 그래프(.ct-chart-scroll): 가장자리에서는 스와이프를 캐러셀로 넘김 ----
    //  iOS Safari 는 중첩 가로 스크롤의 경계에서 한 번의 제스처가 바깥 캐러셀로 이어지지 않아
    //  그래프 위에서 스와이프하면 그 카드에서 멈춘 것처럼 느껴진다. 경계에 닿은 방향이면 JS 로 바깥 트랙을 끌어 준다.
    var rcNested = null;
    document.addEventListener('touchstart', function (ev) {
      if (!ev.touches || ev.touches.length !== 1) { rcNested = null; return; }
      var tg = ev.target;
      var inner = tg && tg.closest ? tg.closest('.ct-chart-scroll') : null;
      if (!inner) { rcNested = null; return; }
      var track = inner.closest ? inner.closest('.rc-track') : null;
      if (!track) { rcNested = null; return; }
      rcNested = { track: track, inner: inner, startX: ev.touches[0].clientX, startY: ev.touches[0].clientY,
                   startSl: track.scrollLeft, startIdx: 0, dx: 0, decided: false, forwarding: false };
    }, { passive: true });
    document.addEventListener('touchmove', function (ev) {
      if (!rcNested) return;
      if (!ev.touches || ev.touches.length !== 1) { rcNested = null; return; }
      var x = ev.touches[0].clientX, y = ev.touches[0].clientY;
      var dx = x - rcNested.startX, dy = y - rcNested.startY;
      if (!rcNested.decided) {
        if (Math.abs(dx) < 8 && Math.abs(dy) < 8) return;
        if (Math.abs(dy) >= Math.abs(dx)) { rcNested = null; return; } // 세로 스크롤은 그대로 둠
        var inner = rcNested.inner;
        var maxSl = Math.max(0, inner.scrollWidth - inner.clientWidth);
        var atEdge = dx < 0 ? (inner.scrollLeft >= maxSl - 1) : (inner.scrollLeft <= 1);
        if (!atEdge) { rcNested = null; return; } // 그래프 자체를 더 스크롤할 수 있으면 그래프에 양보
        rcNested.decided = true;
        rcNested.forwarding = true;
        rcNested.startX = x;
        rcNested.startIdx = reportCarouselIndex(rcNested.track);
        rcNested.startSl = rcNested.track.scrollLeft;
        rcNested.track._rcTargetIdx = null;
        rcNested.track._rcTargetDist = null;
        rcNested.track._rcTouching = true;
      }
      if (rcNested && rcNested.forwarding) {
        if (ev.cancelable) ev.preventDefault();
        var ndx = x - rcNested.startX;
        rcNested.dx = ndx;
        rcNested.track.scrollLeft = rcNested.startSl - ndx;
      }
    }, { passive: false });
    function finishReportCarouselNested() {
      if (!rcNested) return;
      var s = rcNested; rcNested = null;
      if (!s.forwarding) return;
      var track = s.track;
      track._rcTouching = false;
      var car = reportCarouselOf(track);
      if (!car) return;
      var n = track.children.length;
      var w = track.clientWidth || 1;
      var step = 0;
      if (Math.abs(s.dx) >= Math.max(24, w * 0.18)) step = s.dx < 0 ? 1 : -1;
      var target = Math.min(n - 1, Math.max(0, s.startIdx + step));
      goReportCarousel(car, target, true);
    }
    document.addEventListener('touchend', finishReportCarouselNested, { passive: true });
    document.addEventListener('touchcancel', function () { rcNested = null; }, { passive: true });

    // ---- 보고서 캐러셀 폭 변경(회전·리사이즈) 시 현재 카드 재안착 + 높이 재동기화 ----
    var rcResizeTimer = null;
    window.addEventListener('resize', function () {
      if (ui.view !== 'tags') return;
      clearTimeout(rcResizeTimer);
      rcResizeTimer = setTimeout(reflowReportCarousels, 120);
    });

    // ---- 달력 일별 내역 카드: 왼쪽 스와이프 삭제 버튼 / 수정 모달 당겨서 닫기 ----
    var swipeState = null;
    var swipeBlockClickUntil = 0;
    document.addEventListener('pointerdown', function (ev) {
      var content = ev.target.closest ? ev.target.closest('.tx-swipe-content') : null;
      if (!content) return;
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      if (ev.target.closest('[data-action="toggle-settle"], [data-action="day-order-up"], [data-action="day-order-down"]')) return;
      swipeState = { wrap: content.parentElement, content: content, startX: ev.clientX, startY: ev.clientY, dx: 0, dragging: false, pointerId: ev.pointerId, open: content.parentElement.classList.contains('open') };
    });
    document.addEventListener('pointermove', function (ev) {
      if (!swipeState || ev.pointerId !== swipeState.pointerId) return;
      var dx = ev.clientX - swipeState.startX;
      var dy = ev.clientY - swipeState.startY;
      if (!swipeState.dragging) {
        if (Math.abs(dx) < 8 || Math.abs(dx) < Math.abs(dy)) {
          if (Math.abs(dy) > 14) swipeState = null;
          return;
        }
        swipeState.dragging = true;
        swipeState.wrap.classList.add('dragging');
        var allOpen = document.querySelectorAll('.tx-swipe.open');
        for (var i = 0; i < allOpen.length; i++) { if (allOpen[i] !== swipeState.wrap) allOpen[i].classList.remove('open'); }
      }
      var base = swipeState.open ? -76 : 0;
      var pos = Math.min(0, Math.max(-96, base + dx));
      swipeState.content.style.transform = 'translateX(' + pos + 'px)';
      swipeState.dx = dx;
      if (ev.cancelable) ev.preventDefault();
    }, { passive: false });
    function finishSwipe() {
      if (!swipeState) return;
      var s = swipeState; swipeState = null;
      s.wrap.classList.remove('dragging');
      s.content.style.transform = '';
      if (s.dragging) {
        var base = s.open ? -76 : 0;
        var finalPos = base + s.dx;
        s.wrap.classList.toggle('open', finalPos <= -38);
        swipeBlockClickUntil = Date.now() + 260;
      }
    }
    document.addEventListener('pointerup', finishSwipe);
    document.addEventListener('pointercancel', finishSwipe);
    document.addEventListener('click', function (ev) {
      if (Date.now() < swipeBlockClickUntil && ev.target.closest && ev.target.closest('.tx-swipe-content')) {
        ev.preventDefault(); ev.stopPropagation();
      }
    }, true);

    // ---- 거래 내역 길게 누르기(long-press) → '선택 중' 모드 진입 + 누른 거래 즉시 체크 ----
    // 달력 날짜 패널(#dayPanel) · 일일 탭(.daily-day-group) 의 거래 행만 대상(선택 바를 쓰는 두 화면).
    // 450ms 유지 시 발동 · 10px 넘게 움직이면 취소 · 발동 직후의 click 1회는 무시해 수정 팝업이 같이 열리지 않게 한다.
    var LP_MS = 450;
    var LP_MOVE_PX = 10;
    var lpState = null;
    var lpSwallowClick = false;
    function lpCancel() {
      if (lpState) { clearTimeout(lpState.timer); lpState = null; }
    }
    function lpRowOf(target) {
      if (!target || !target.closest) return null;
      if (target.closest('button, a, input, select, [data-action="toggle-settle"], [data-action="day-order-up"], [data-action="day-order-down"]')) return null;
      var row = target.closest('.tx-item');
      if (!row || !row.closest('#dayPanel, .daily-day-group')) return null;
      return row;
    }
    document.addEventListener('pointerdown', function (ev) {
      lpSwallowClick = false; // 새 제스처 시작 — 이전 길게 누르기에서 남은 클릭 무시 해제
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      if (ui.select && ui.select.on) return; // 이미 '선택 중' 이면 기존 탭/체크 토글만 그대로 사용
      var row = lpRowOf(ev.target);
      if (!row) return;
      var lpId = row.getAttribute('data-txn-id') || row.getAttribute('data-id');
      if (!lpId) return;
      lpCancel();
      lpState = {
        id: lpId,
        scope: row.closest('#dayPanel') ? 'day' : 'daily',
        pointerId: ev.pointerId,
        startX: ev.clientX,
        startY: ev.clientY,
        timer: setTimeout(function () {
          if (!lpState) return;
          var st = lpState; lpState = null;
          if (ui.select && ui.select.on) return;
          // '선택 중' 모드로 진입하고 누른 거래 1건을 바로 체크
          ui.select = { on: true, scope: st.scope, ids: [st.id] };
          lpSwallowClick = true;
          clearTxSelection(); // 혹시 남아 있는 iOS 텍스트 선택 핸들/말풍선 제거
          try { if (navigator.vibrate) navigator.vibrate(15); } catch (e) { /* 미지원 환경 무시 */ }
          renderApp();
        }, LP_MS)
      };
    });
    document.addEventListener('pointermove', function (ev) {
      if (!lpState || ev.pointerId !== lpState.pointerId) return;
      var dx = ev.clientX - lpState.startX, dy = ev.clientY - lpState.startY;
      if (dx * dx + dy * dy > LP_MOVE_PX * LP_MOVE_PX) lpCancel();
    });
    document.addEventListener('pointerup', function (ev) {
      if (lpState && ev.pointerId === lpState.pointerId) lpCancel();
    });
    document.addEventListener('pointercancel', function (ev) {
      if (lpState && ev.pointerId === lpState.pointerId) lpCancel();
    });
    window.addEventListener('scroll', lpCancel, true);
    window.addEventListener('blur', lpCancel);
    // 길게 누르기가 발동한 직후 손을 떼며 생기는 click 1회 차단 → #txEditModal 미오픈(선택 토글 해제도 방지)
    document.addEventListener('click', function (ev) {
      if (!lpSwallowClick) return;
      lpSwallowClick = false;
      ev.preventDefault(); ev.stopPropagation();
      if (ev.stopImmediatePropagation) ev.stopImmediatePropagation();
    }, true);
    // ---- iOS Safari 거래 행 길게 누름 텍스트 선택·말풍선 차단 (CSS + selectstart + selectionchange 3중 방어) ----
    // 실제 편집 필드(input·textarea·select·contenteditable)는 대상에서 제외한다.
    function txRowForGuard(target) {
      if (!target || !target.closest) return null;
      if (target.closest('input, textarea, select, [contenteditable="true"]')) return null;
      return target.closest('.tx-item, .tx-swipe, .tx-row, [data-txn-id], [data-tx-id]');
    }
    function clearTxSelection() {
      try {
        var s = window.getSelection ? window.getSelection() : null;
        if (s && s.rangeCount && !s.isCollapsed) s.removeAllRanges();
      } catch (e) { /* 미지원 환경 무시 */ }
    }
    document.addEventListener('selectstart', function (ev) {
      if (txRowForGuard(ev.target)) ev.preventDefault();
    }, true);
    // iOS 롱프레스 말풍선·컨텍스트 메뉴 방지 (거래 행과 하위 텍스트 요소 전체)
    document.addEventListener('contextmenu', function (ev) {
      if (txRowForGuard(ev.target)) ev.preventDefault();
    });
    // iOS 가 선택을 시작하면(selectionchange) 거래 행 안의 선택은 즉시 해제한다
    document.addEventListener('selectionchange', function () {
      var s = window.getSelection ? window.getSelection() : null;
      if (!s || !s.rangeCount || s.isCollapsed) return;
      var node = s.anchorNode;
      var el = node ? (node.nodeType === 1 ? node : node.parentElement) : null;
      if (!el || !el.closest) return;
      if (el.closest('input, textarea, select, [contenteditable="true"]')) return;
      if (el.closest('.tx-item, .tx-swipe, .tx-row, [data-txn-id], [data-tx-id]')) clearTxSelection();
    });

    // ---- 달력 그리드 좌우 스와이프 → 이전 달(오른쪽) / 다음 달(왼쪽) ----
    var calSwipe = null;
    var calSwipeBlockClickUntil = 0;
    document.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      var grid = ev.target.closest ? ev.target.closest('.cal-card .cal-grid') : null;
      if (!grid) return;
      calSwipe = { startX: ev.clientX, startY: ev.clientY, dx: 0, dy: 0, dragging: false, pointerId: ev.pointerId };
    });
    document.addEventListener('pointermove', function (ev) {
      if (!calSwipe || ev.pointerId !== calSwipe.pointerId) return;
      var dx = ev.clientX - calSwipe.startX;
      var dy = ev.clientY - calSwipe.startY;
      if (!calSwipe.dragging) {
        if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 10) { calSwipe = null; return; }
        if (Math.abs(dx) < 12 || Math.abs(dx) < Math.abs(dy) * 1.2) return;
        calSwipe.dragging = true;
      }
      calSwipe.dx = dx; calSwipe.dy = dy;
      if (ev.cancelable) ev.preventDefault();
    }, { passive: false });
    function finishCalSwipe(ev) {
      if (!calSwipe) return;
      var cs = calSwipe;
      if (ev && ev.pointerId != null && ev.pointerId !== cs.pointerId) return;
      calSwipe = null;
      if (!cs.dragging) return;
      calSwipeBlockClickUntil = Date.now() + 280;
      if (Math.abs(cs.dx) >= 48 && Math.abs(cs.dx) > Math.abs(cs.dy) * 1.4) {
        if (cs.dx > 0) setMonth(addMonths(ui.month, -1));
        else setMonth(addMonths(ui.month, 1));
      }
    }
    document.addEventListener('pointerup', finishCalSwipe);
    document.addEventListener('pointercancel', function () { calSwipe = null; });
    document.addEventListener('click', function (ev) {
      if (Date.now() < calSwipeBlockClickUntil && ev.target.closest && ev.target.closest('.cal-card')) {
        ev.preventDefault(); ev.stopPropagation();
      }
    }, true);

    // ---- 더보기 하위 화면 오른쪽 스와이프 → ‹ 더보기 (뒤로 가기) ----
    var backSwipe = null;
    var backSwipeBlockClickUntil = 0;
    function settingsSubOpen() { return ui.view === 'settings' && !!ui.settingsTab && ui.settingsTab !== 'menu'; }
    document.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType === 'mouse' && ev.button !== 0) return;
      if (!settingsSubOpen()) return;
      var t = ev.target;
      if (t && t.closest && t.closest('input, select, textarea, [contenteditable="true"], .table-wrap, .preview-scroll, .tabs, .subtabs, .sum-items, .cal-card, .modal-backdrop, #modalRoot, .picker-backdrop, .bottom-nav')) return;
      backSwipe = { startX: ev.clientX, startY: ev.clientY, dx: 0, dy: 0, dragging: false, pointerId: ev.pointerId };
    });
    document.addEventListener('pointermove', function (ev) {
      if (!backSwipe || ev.pointerId !== backSwipe.pointerId) return;
      var dx = ev.clientX - backSwipe.startX;
      var dy = ev.clientY - backSwipe.startY;
      if (!backSwipe.dragging) {
        if (Math.abs(dy) > Math.abs(dx) && Math.abs(dy) > 10) { backSwipe = null; return; }
        if (dx < -12 && Math.abs(dx) > Math.abs(dy)) { backSwipe = null; return; }
        if (dx < 12 || dx < Math.abs(dy) * 1.2) return;
        backSwipe.dragging = true;
      }
      backSwipe.dx = dx; backSwipe.dy = dy;
    }, { passive: true });
    function finishBackSwipe(ev) {
      if (!backSwipe) return;
      var bs = backSwipe;
      if (ev && ev.pointerId != null && ev.pointerId !== bs.pointerId) return;
      backSwipe = null;
      if (!bs.dragging) return;
      if (!settingsSubOpen()) return;
      if (bs.dx >= 48 && bs.dx > Math.abs(bs.dy) * 1.4) {
        backSwipeBlockClickUntil = Date.now() + 280;
        ui.settingsTab = '';
        renderApp();
        window.scrollTo(0, 0);
        toast('더보기로 돌아왔습니다', 'ok');
      }
    }
    document.addEventListener('pointerup', finishBackSwipe);
    document.addEventListener('pointercancel', function () { backSwipe = null; });
    document.addEventListener('click', function (ev) {
      if (Date.now() < backSwipeBlockClickUntil) { ev.preventDefault(); ev.stopPropagation(); }
    }, true);

    var editPull = null;
    function editPullStart(y, x, m) {
      if (m.scrollTop > 0) return null;
      return { m: m, startY: y, startX: x, dy: 0, dragging: false };
    }
    function editPullMove(ev, y, x) {
      if (!editPull) return;
      var dy = y - editPull.startY;
      var dx = x - editPull.startX;
      if (dy <= 0 || Math.abs(dx) > Math.abs(dy)) { if (!editPull.dragging) return; }
      if (!editPull.dragging) {
        if (dy < 8) return;
        editPull.dragging = true;
        editPull.m.classList.add('tx-pulling');
      }
      editPull.dy = dy;
      editPull.m.style.transform = 'translateY(' + Math.min(180, dy * 0.55) + 'px)';
      if (ev && ev.cancelable) ev.preventDefault();
    }
    function editPullEnd() {
      if (!editPull) return;
      var p = editPull; editPull = null;
      p.m.classList.remove('tx-pulling');
      p.m.style.transform = '';
      if (p.dragging && p.dy >= 68) { userCloseModal(); }
    }
    document.addEventListener('pointerdown', function (ev) {
      if (ev.pointerType === 'touch') return;
      var m = ev.target.closest ? ev.target.closest('#txEditModal, #catDrillModal, #settleDrillModal, #recModal') : null;
      if (!m || ev.button !== 0) return;
      editPull = editPullStart(ev.clientY, ev.clientX, m);
    });
    document.addEventListener('pointermove', function (ev) {
      if (ev.pointerType === 'touch') return;
      editPullMove(ev, ev.clientY, ev.clientX);
    }, { passive: false });
    document.addEventListener('pointerup', function (ev) { if (ev.pointerType !== 'touch') editPullEnd(); });
    document.addEventListener('pointercancel', function (ev) { if (ev.pointerType !== 'touch') editPullEnd(); });
    document.addEventListener('touchstart', function (ev) {
      if (!ev.touches || ev.touches.length !== 1) return;
      var m = ev.target.closest ? ev.target.closest('#txEditModal, #catDrillModal, #settleDrillModal, #recModal') : null;
      if (!m) return;
      editPull = editPullStart(ev.touches[0].clientY, ev.touches[0].clientX, m);
    }, { passive: true });
    document.addEventListener('touchmove', function (ev) {
      if (!editPull || !ev.touches || ev.touches.length !== 1) return;
      editPullMove(ev, ev.touches[0].clientY, ev.touches[0].clientX);
    }, { passive: false });
    document.addEventListener('touchend', function () { editPullEnd(); });
    document.addEventListener('touchcancel', function () { editPullEnd(); });

    document.addEventListener('focusout', function () { setTimeout(flushPendingSync, 0); });
  }

  // ===========================================================================
  // 23. 부팅
  // ===========================================================================
  function boot() {
    bindEvents();
    initPullToRefresh();
    var s = loadSession();
    if (s && s.mode === 'demo') {
      session = { mode: 'demo' };
      store = loadStore();
      enterApp();
    } else if (s && s.mode === 'supabase' && s.accessToken) {
      session = s;
      ui.loginTab = 'supabase';
      byId('loginRoot').innerHTML = loginLoadingHtml();
      byId('appRoot').hidden = true;
      byId('loginRoot').hidden = false;
      loadFromSupabase().then(function () { enterApp(); startSyncTimers(); }, function (e) {
        if (e && e.auth) return;
        ui.screen = 'login';
        store = null;
        SYNC_STATE.loginNotice = '데이터를 불러오지 못했습니다: ' + friendlyDbError(e);
        renderLogin();
      });
    } else {
      if (s && s.mode === 'supabase') clearSession();
      session = null;
      ui.screen = 'login';
      renderLogin();
    }
    // PWA 매니페스트는 정적 파일(manifest.webmanifest)을 <head>에서 링크한다.
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
