const API = 'http://127.0.0.1:8000/api/v1';
const CATEGORIES = ['全部', '学习', '学分与毕业', '选课', '考试', '奖助评优', '图书馆', '校园卡', '宿舍', '食堂', '校园网络', '办事流程', '实习就业', '校园生活', '其他'];
document.addEventListener('click', event => {
  const link = event.target.closest('[data-jump-answer]');
  if (link) sessionStorage.setItem('muc_jump_answer', link.dataset.jumpAnswer);
});
window.addEventListener('hashchange', () => {
  const aid = sessionStorage.getItem('muc_jump_answer');
  if (!aid) return;
  let tries = 0;
  const locate = () => {
    const target = document.getElementById('answer-' + aid);
    if (target) { target.scrollIntoView({ behavior: 'smooth', block: 'center' }); target.classList.add('answer-focus'); setTimeout(() => target.classList.remove('answer-focus'), 1800); sessionStorage.removeItem('muc_jump_answer'); return; }
    if (++tries < 30) setTimeout(locate, 200);
  };
  locate();
});
const answerJumpWatcher = setInterval(() => {
  const aid = sessionStorage.getItem('muc_jump_answer');
  if (!aid || !location.hash.startsWith('#question/')) return;
  const target = document.getElementById('answer-' + aid);
  if (!target) return;
  target.scrollIntoView({ behavior: 'smooth', block: 'center' });
  target.classList.add('answer-focus');
  setTimeout(() => target.classList.remove('answer-focus'), 1800);
  sessionStorage.removeItem('muc_jump_answer');
}, 250);
// 追问使用回答卡片内嵌输入区，避免与正式提问混淆
document.addEventListener('click', (event) => {
  const trigger = event.target.closest('[data-comment]');
  if (!trigger) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  const host = trigger.closest('[data-answer]') || trigger.parentElement;
  if (host && !host.querySelector('.followup-box')) {
    const box = document.createElement('div');
    box.className = 'followup-box';
    box.innerHTML = '<div class="followup-label">追问这条回答</div><textarea class="followup-input" rows="3" placeholder="补充你的具体情况，和回答同学继续交流…"></textarea><div class="followup-actions"><button type="button" class="btn btn-ghost followup-cancel">取消</button><button type="button" class="btn btn-primary followup-submit">发送追问</button></div>';
    host.appendChild(box);
    box.querySelector('textarea').focus();
  }
});
document.addEventListener('click', async (event) => {
  const cancel = event.target.closest('.followup-cancel');
  if (cancel) { cancel.closest('.followup-box')?.remove(); return; }
  const submit = event.target.closest('.followup-submit');
  if (!submit) return;
  const box = submit.closest('.followup-box');
  const text = box.querySelector('.followup-input').value.trim();
  if (!text) { box.querySelector('.followup-input').focus(); return; }
  const answer = submit.closest('[data-answer]');
  const aid = answer?.dataset.answer;
  if (!aid) return;
  submit.disabled = true;
  try {
    await api(`/answers/${aid}/comments`, { method:'POST', body:{ body:text } });
    box.remove();
    if (typeof currentQuestionId !== 'undefined' && currentQuestionId) await renderQuestion(currentQuestionId);
  } finally { submit.disabled = false; }
});
document.addEventListener('click', (event) => {
  const fav = event.target.closest('[data-fav]');
  if (!fav) return;
  const old = document.querySelector('.favorite-toast');
  old?.remove();
  const toast = document.createElement('div');
  toast.className = 'favorite-toast';
  toast.textContent = /已收藏|取消收藏/.test(fav.textContent) ? fav.textContent.trim() : '收藏状态已更新';
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 1800);
});

function addAnswerFavoriteButtons() {
  document.querySelectorAll('.reply-card[data-answer], .reply-card').forEach(card => {
    const like = card.querySelector('[data-answer-like]');
    if (!like || card.querySelector('[data-answer-fav]')) return;
    const count = (like.textContent.match(/\d+/) || ['0'])[0];
    like.textContent = '👍 有帮助 ' + count;
    const id = like.dataset.answerLike;
    const b = document.createElement('button');
    b.className = 'action answer-fav-button';
    b.dataset.answerFav = id;
    b.textContent = '🔖 收藏回答';
    like.after(b);
    b.onclick = () => safe(async () => { if (!requireLogin(() => render())) return; const x = await api('/answers/' + id + '/favorite', 'POST'); b.classList.toggle('saved', x.favorited); b.textContent = x.favorited ? '🔖 已收藏回答' : '🔖 收藏回答'; notify(x.favorited ? '回答已收藏' : '已取消收藏回答'); });
  });
}
const answerButtonObserver = new MutationObserver(addAnswerFavoriteButtons);
answerButtonObserver.observe(document.body, { childList: true, subtree: true });
async function syncQuestionFavoriteVisual() {
  const fav = document.querySelector('#fav');
  const match = location.hash.match(/^#question\/(\d+)/);
  if (!fav || !match || state.mode === 'checking') return;
  try {
    const saved = await api('/me/favorites');
    const active = saved.some(q => q.id === Number(match[1]));
    const label = active ? '★ 已收藏' : '☆ 收藏';
    fav.classList.toggle('is-active', active);
    if (fav.textContent !== label) fav.textContent = label;
  } catch (_) { /* 未登录时保持默认状态 */ }
}
new MutationObserver(() => setTimeout(syncQuestionFavoriteVisual, 0)).observe(document.body, { childList: true, subtree: true });
async function syncAnswerFavoriteVisual() {
  if (state.mode === 'checking' || !location.hash.startsWith('#question/')) return;
  try {
    const saved = await api('/me/answer-favorites');
    const ids = new Set(saved.map(a => Number(a.answer_id || a.id)));
    document.querySelectorAll('[data-answer-fav]').forEach(button => {
      const active = ids.has(Number(button.dataset.answerFav));
      const label = active ? '🔖 已收藏回答' : '🔖 收藏回答';
      button.classList.toggle('saved', active);
      if (button.textContent !== label) button.textContent = label;
    });
  } catch (_) { /* 未登录时保持默认状态 */ }
}
new MutationObserver(() => setTimeout(syncAnswerFavoriteVisual, 0)).observe(document.body, { childList: true, subtree: true });
const CATEGORY_ICONS = {
    '全部': '✨', '学习': '📚', '学分与毕业': '🎓', '选课': '🧭', '考试': '✏️',
    '奖助评优': '🏆', '图书馆': '📖', '校园卡': '💳', '宿舍': '🏠', '食堂': '🍚',
    '校园网络': '📶', '办事流程': '📁', '实习就业': '💼', '校园生活': '🌿', '其他': '💬'
};
const demoTopics = {
    学分与毕业: ['培养方案在哪里查', '如何确认已修学分', '学分不足如何补修', '跨专业课程能否计入学分', '学分认定要提交哪些材料', '毕业资格审核何时进行', '课程替代申请怎么办理', '成绩单与学分记录不一致怎么办', '转专业后的学分如何计算', '毕业要求变化以哪个版本为准'],
    奖助评优: ['奖学金申请通知在哪里看', '评奖评优需要准备哪些材料', '奖学金申请截止时间怎么确认', '综测成绩有疑问怎么办', '助学金申请流程是什么', '家庭经济困难认定如何办理', '获奖证明在哪里下载', '同一学年能否申请多个奖项', '奖学金名单公示在哪里看', '申请材料需要学院盖章吗'],
    学习: ['高数复习从哪里开始', '专业课笔记怎么整理', '小组作业如何分工', '课程论文怎样选题', '文献综述如何入门', '英语听力如何练习', '课堂展示怎样准备', '实验报告怎么写', '跨专业选修课跟不上怎么办', '多门作业如何安排'],
    选课: ['怎样了解课程工作量', '课程时间冲突如何取舍', '没选上课怎么办', '退课前要注意什么', '名额已满还能补选吗', '课程考核方式从哪里看', '不同老师的课程怎么选', '跨校区上课时间如何安排', '辅修课程怎么规划', '毕业学分怎么核对'],
    考试: ['考试周如何安排复习', '开卷考试资料怎么准备', '补考信息从哪里看', '四六级备考怎么开始', '考试焦虑怎么调整', '考研和课程如何兼顾', '线上考试故障怎么办', '错题本怎么使用', '口语考试如何练习', '成绩有疑问怎么办'],
    图书馆: ['新生如何开通借阅', '座位预约在哪里', '图书已借出能预约吗', '电子资源校外怎么访问', '归还日期在哪里看', '找不到书架怎么办', '图书可以续借吗', '自习室遗失物品怎么办', '外文文献如何检索', '讨论区和安静区怎么区分'],
    校园卡: ['校园卡丢了怎么办', '实体卡和虚拟卡有什么区别', '充值后余额没更新怎么办', '门禁刷卡失败怎么办', '新生在哪里领卡', '换手机号后怎么改信息', '食堂重复扣款怎么核实', '校园卡损坏怎么补办', '离校时余额怎么办', '虚拟卡二维码打不开怎么办'],
    宿舍: ['宿舍网络不稳定怎么办', '宿舍漏水怎么报修', '室友作息不同怎么沟通', '门禁权限异常怎么办', '假期留校住宿怎么申请', '公共区域卫生怎么分工', '换宿舍流程是什么', '用电规定在哪里看', '宿舍物品丢失怎么办', '空调故障怎么报修'],
    食堂: ['食堂营业时间在哪里看', '素食选择有哪些', '饭卡扣款异常怎么办', '菜品过敏原怎么确认', '早八早餐怎么安排', '晚课结束还能吃什么', '食堂高峰怎么避开', '卫生问题怎么反馈', '不同校区食堂怎么查', '消费记录在哪里看'],
    校园网络: ['新生如何连校园网', '校园网登录失败怎么办', '有线和无线网络怎么选', '教务系统打不开怎么办', '校园网密码怎么重置', '手机有网电脑没网怎么办', '校外如何访问校内资源', '网络报修提供什么信息', '教学楼信号弱怎么反馈', '校园邮箱怎么登录'],
    办事流程: ['在读证明怎么申请', '学生证丢失怎么补办', '请假流程在哪里看', '成绩单怎么获取', '奖学金材料怎么准备', '困难认定需要什么材料', '学籍信息错误怎么办', '活动场地怎么申请', '个人信息变化怎么更新', '毕业手续怎么办理'],
    实习就业: ['实习简历怎么写', '没有实习经历怎么办', '招聘信息怎么辨别', '实习与上课冲突怎么办', '面试怎么介绍项目', '就业协议要注意什么', '保研材料如何整理', '考研和求职如何兼顾', '怎样向学长学姐请教', '毕业论文和实习如何安排']
};
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const state = { mode: 'checking', page: 1, q: '', category: '', sort: 'newest', current: null };
let authKind = 'login', afterAuth = null;
function currentUser() { try { return JSON.parse(localStorage.getItem('muc_qa_user') || 'null') } catch { return null } }
function setUser(u) { localStorage.setItem('muc_qa_user', JSON.stringify(u)); renderHeader() }
function notify(s) { $('#notice').textContent = s; setTimeout(() => { if ($('#notice').textContent === s) $('#notice').textContent = '' }, 5000) }
function renderHeader() { const u = currentUser(); $('#authButton').textContent = u ? u.username + ' · 退出' : '登录 / 注册'; $('#mode').textContent = state.mode === 'demo' ? '个人演示' : '连接后端'; $('#mode').classList.toggle('live', state.mode === 'live') }
function requireLogin(next) { if (currentUser()) return true; afterAuth = next; openAuth(); return false }
function openAuth(kind = 'login') { $('#modal').hidden = false; setAuthKind(kind); $('#authSwitch').hidden = state.mode === 'demo'; $('#passwordField').hidden = state.mode === 'demo'; $('#passwordField input').required = state.mode === 'live'; $('#emailField').hidden = state.mode === 'demo' || kind !== 'register'; $('#authHint').textContent = state.mode === 'demo' ? '输入昵称即可体验。数据只保存在当前浏览器，请勿填写真实账号或密码。' : '登录后可以提问、回答和收藏。'; $('#authForm [name=username]').focus() }
function closeAuth() { $('#modal').hidden = true; afterAuth = null }
function setAuthKind(kind) { authKind = kind; $('#loginTab').classList.toggle('active', kind === 'login'); $('#registerTab').classList.toggle('active', kind === 'register'); $('#emailField').hidden = kind !== 'register'; $('#emailField input').required = kind === 'register' }
async function liveRequest(path, method = 'GET', body) {
    const token = localStorage.getItem('muc_qa_token');
    const res = await fetch(API + path, { method, headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: 'Bearer ' + token } : {}) }, body: body ? JSON.stringify(body) : undefined });
    if (res.status === 204) return null;
    const data = await res.json();
    if (!res.ok) throw Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
    return data;
}
function safeUrl(value) { try { const url = new URL(value); return ['http:', 'https:'].includes(url.protocol) ? url.href : '' } catch { return '' } }
const EXTRA_DEMO_QUESTIONS = [
    ['学习', '小组作业第一次开会应该先确定哪些事情？'],
    ['学习', '课程论文找不到合适的参考文献怎么办？'],
    ['选课', '选课前怎么判断一门课的作业量？'],
    ['考试', '考试周多门课程撞在一起怎么安排复习？'],
    ['图书馆', '图书馆座位预约后临时有事怎么办？'],
    ['校园卡', '校园卡充值后余额没有及时更新怎么办？'],
    ['宿舍', '宿舍公共区域卫生怎么和室友分工？'],
    ['食堂', '晚课结束后还有哪些地方可以买到饭？'],
    ['校园网络', '手机能连校园网但电脑连不上怎么办？'],
    ['办事流程', '在读证明一般可以在哪里申请？'],
    ['实习就业', '没有正式实习经历时简历怎么写？'],
    ['校园生活', '第一次参加校园活动需要提前准备什么？'],
    ['学分与毕业', '转专业后原来的课程学分怎么确认？'],
    ['奖助评优', '申请奖助材料需要学院盖章怎么办？'],
    ['其他', '有没有适合新生认识同学的校园活动？']
];

function sourceHtml(a) { const url = safeUrl(a.source_url); const parts = []; if (a.source_name) parts.push('来源：' + esc(a.source_name)); if (a.applicable_scope) parts.push('适用范围：' + esc(a.applicable_scope)); if (a.information_updated_at) parts.push('信息时间：' + esc(a.information_updated_at)); if (a.updated_at && a.updated_at !== a.created_at) parts.push('回答编辑于：' + esc(String(a.updated_at).slice(0, 10))); const source = parts.length || url ? '<div class="source-meta">' + (a.source_name === '同学经验参考' ? '<strong>平台参考内容</strong> · 不能替代学校最新通知或个人判断<br>' : '') + parts.join(' · ') + (url ? ' · <a target="_blank" rel="noopener noreferrer" href="' + esc(url) + '">查看来源 ↗</a>' : '') + '</div>' : ''; const comments = (a.comments || []).map(c => '<div class="answer-comment"><b>' + esc(c.author) + '</b><span>' + esc(c.body) + '</span></div>').join(''); return source + '<div class="answer-comments"><div class="comments-title">同学留言 ' + ((a.comments || []).length ? '(' + a.comments.length + ')' : '') + '</div>' + comments + '<button class="action comment-button" data-comment="' + a.id + '" type="button">留言 / 追问</button></div>' }
function migrateExtraDemoQuestions(d) {
    if ((d.schema_version || 1) >= 3) return d;
    for (const [category, title] of EXTRA_DEMO_QUESTIONS) {
        if (d.questions.some(q => q.title === title)) continue;
        d.questions.push({ id: d.nextId++, author_id: 1, author: '演示同学', title, body: '这是一个演示问题，欢迎同学分享自己的经验。涉及具体时间、地点和办理流程时，请以学校最新通知为准。', category, is_resolved: 0, accepted_answer_id: null, answer_count: 0, created_at: '2026-11-28' });
    }
    d.schema_version = 3;
    saveDemo(d);
    return d;
}
function addDemoReferenceAnswers(d) {
  if (d.reference_answers_version === 2) return d;
    const answers = [
      ['学习', '小组作业第一次开会应该先确定哪些事情？', '建议先确定目标、分工、时间表和交付格式，再约定共享文档与沟通方式。第一次会议不必把细节全部定死，但要留下下一步负责人。'],
      ['学习', '课程论文找不到合适的参考文献怎么办？', '先从课程大纲、教材目录和学校图书馆数据库检索，再用关键词逐步缩小范围。引用前核对作者、年份和来源，避免直接复制网络内容。'],
      ['选课', '选课前怎么判断一门课的作业量？', '可以查看课程简介、考核方式和往年课程评价，并向修过课的同学了解每周作业、考勤和期末占比。最终以任课老师最新说明为准。'],
      ['考试', '考试周多门课程撞在一起怎么安排复习？', '先列出考试时间和各科重点，按紧急程度分配整块时间，每天留出一次回顾和机动时间。遇到冲突应尽早向老师或学院咨询。'],
      ['图书馆', '图书馆座位预约后临时有事怎么办？', '尽快在预约系统取消或按规定释放座位，避免长期占座。不同校区规则可能不同，请以图书馆公告为准。'],
      ['校园卡', '校园卡充值后余额没有及时更新怎么办？', '先确认支付是否成功并等待系统同步，再重新刷卡或查询余额。保留支付记录，若长时间未到账可联系校园卡服务中心核查。'],
      ['宿舍', '宿舍公共区域卫生怎么和室友分工？', '可以按区域或按周轮值，先约定清洁标准和轮换时间，再在群里简单记录完成情况。涉及公共设施的问题及时联系宿管。'],
      ['食堂', '晚课结束后还有哪些地方可以买到饭？', '可优先查看食堂、校园便利店和自助售卖点的当日营业时间。各校区安排会调整，建议以校内地图或后勤通知为准。'],
      ['校园网络', '手机能连校园网但电脑连不上怎么办？', '先检查电脑无线开关、认证页面和时间设置，忘记网络后重新连接；仍无法使用时记录设备提示，联系网络服务台处理。'],
      ['办事流程', '在读证明一般可以在哪里申请？', '通常可在教务系统、学生事务大厅或学院办公室申请，部分场景支持自助打印。具体入口和盖章要求以学校当前流程为准。'],
      ['实习就业', '没有正式实习经历时简历怎么写？', '可以突出课程项目、社团实践、竞赛和可量化成果，按“做了什么—怎么做—结果如何”描述，不要虚构经历。'],
      ['校园生活', '第一次参加校园活动需要提前准备什么？', '先确认时间地点、报名要求和着装或材料，再预留到场时间。第一次参加以熟悉流程和认识同学为主。'],
      ['学分与毕业', '转专业后原来的课程学分怎么确认？', '整理成绩单和课程大纲，向新专业教学秘书确认哪些课程可认定、哪些需要补修，并以学院书面或系统结果为准。'],
      ['奖助评优', '申请奖助材料需要学院盖章怎么办？', '先查看通知中的盖章顺序和材料清单，按要求准备原件及复印件，提前联系辅导员或学院事务老师确认办理时间。'],
      ['其他', '有没有适合新生认识同学的校园活动？', '可以关注学院迎新、社团招新、志愿服务和兴趣社群活动，选择感兴趣且时间合适的参加，并核验官方发布渠道。'],
        ['学分与毕业', '我当时是先看本年级培养方案，再对照教务系统里的成绩记录。发现学分对不上时，建议把成绩单和课程信息整理好，去问学院教务老师。不同年级要求可能不一样，最好以本年级方案为准。'],
        ['选课', '可以先比较课程的必修性质、考核方式和上课时间，再决定是否调整。涉及培养方案的课程，建议先问学院教务老师，不要只按学长学姐的旧经验操作。'],
        ['图书馆', '可以先确认校园卡或借阅权限是否开通，再在图书馆系统里查图书位置和借阅状态。预约、续借和逾期规则可能会调整，具体以图书馆最新说明为准。'],
        ['校园卡', '如果校园卡丢了，建议先尽快挂失，再按照校园卡服务说明办理补卡。涉及余额和补卡费用时，最好直接查看服务平台的最新通知。'],
        ['宿舍', '可以先判断是自己的设备断网，还是整个宿舍都不稳定。如果多个设备都受影响，记录楼栋、房间和发生时间，再联系校园网络或宿舍报修渠道。'],
        ['学习', '可以先把任务拆成小块，列出最晚完成时间，再安排每天能完成的一两项。课程作业和考试复习同时进行时，先处理有明确截止时间的内容会比较稳。']
    ];
    for (const entry of answers) {
      const category = entry[0];
      const title = entry.length === 3 ? entry[1] : null;
      const body = entry.length === 3 ? entry[2] : entry[1];
      const q = d.questions.find(item => item.category === category && (!title || item.title === title) && !d.answers.some(a => a.question_id === item.id));
        if (!q) continue;
        const answer = { id: d.nextId++, question_id: q.id, author_id: 2, author: '小林同学', body, source_name: '同学经验参考', source_url: null, applicable_scope: '经验分享，请核对最新通知', information_updated_at: '2026-11-28', created_at: '2026-11-28', updated_at: '2026-11-28', comments: [] };
        d.answers.push(answer);
    }
    if (!d.users.some(user => user.id === 2)) d.users.push({ id: 2, username: '小林同学' });
    d.reference_answers_version = 1;
    saveDemo(d);
    return d;
}
function demoStore() { let d; try { d = JSON.parse(localStorage.getItem('muc_qa_demo') || 'null') } catch { } if (d) { if ((d.schema_version || 1) < 2) { for (const category of ['学分与毕业', '奖助评优']) for (const title of demoTopics[category]) d.questions.push({ id: d.nextId++, author_id: 1, author: '演示同学', title: title + '？', body: '演示提问：想听听大家的经验和建议。具体办理方式请以学校最新官方通知为准。', category, is_resolved: 0, accepted_answer_id: null, answer_count: 0, created_at: '2026-11-02' }); d.schema_version = 2; saveDemo(d) } return addDemoReferenceAnswers(migrateExtraDemoQuestions(d)) } let id = 0; const questions = Object.entries(demoTopics).flatMap(([category, titles]) => titles.map(t => ({ id: ++id, author_id: 1, author: '演示同学', title: t + '？', body: '演示提问：想听听大家的经验和建议。具体办理方式请以学校最新官方通知为准。', category, is_resolved: 0, accepted_answer_id: null, answer_count: 0, created_at: '2026-11-02' }))); d = { users: [{ id: 1, username: '演示同学' }], questions, answers: [], favorites: [], answer_favorites: [], likes: [], nextId: id + 1, schema_version: 2 }; return addDemoReferenceAnswers(migrateExtraDemoQuestions(d)) }
function saveDemo(d) { localStorage.setItem('muc_qa_demo', JSON.stringify(d)) }
function demoUser() { return currentUser() }
function mustDemoUser() { const u = demoUser(); if (!u) throw Error('请先登录'); return u }
function demoApi(path, method = 'GET', body) {
    const d = demoStore(), u = demoUser(); let m;
    const question = id => { const q = d.questions.find(x => x.id === +id); if (!q) throw Error('问题不存在'); return q };
    const answer = id => { const a = d.answers.find(x => x.id === +id); if (!a) throw Error('回答不存在'); return a };
    const own = x => { if (x.author_id !== mustDemoUser().id) throw Error('只能修改自己的内容') };
    const qdata = q => ({ ...q, answer_count: d.answers.filter(a => a.question_id === q.id).length });
    const adata = a => ({ ...a, likes: d.likes.filter(x => x.answer_id === a.id).length });
    if (path === '/auth/register') { if (d.users.some(x => x.username === body.username)) throw Error('昵称已存在'); const user = { id: d.nextId++, username: body.username }; d.users.push(user); saveDemo(d); return { id: user.id, username: user.username } }
    if (path === '/auth/login') { let x = d.users.find(x => x.username === body.username); if (!x) { x = { id: d.nextId++, username: body.username }; d.users.push(x); saveDemo(d) } return { access_token: 'demo', user: { id: x.id, username: x.username } } }
    if (path === '/me') return mustDemoUser();
    if (path === '/me/favorites') return d.favorites.filter(x => x.user_id === mustDemoUser().id).map(x => qdata(question(x.question_id)));
    if (path.startsWith('/questions?')) { const p = new URLSearchParams(path.slice(11)); let list = d.questions.filter(x => (!p.get('q') || (x.title + x.body).toLowerCase().includes(p.get('q').toLowerCase())) && (!p.get('category') || x.category === p.get('category'))); const sort = p.get('sort'); list.sort((a, b) => sort === 'oldest' ? a.id - b.id : sort === 'most_answered' ? qdata(b).answer_count - qdata(a).answer_count || b.id - a.id : sort === 'hot' ? (qdata(b).answer_count * 5 + (qdata(b).favorites_count || 0) * 2) - (qdata(a).answer_count * 5 + (qdata(a).favorites_count || 0) * 2) || b.id - a.id : b.id - a.id); const page = +(p.get('page') || 1), size = +(p.get('size') || 10); return { items: list.slice((page - 1) * size, page * size).map(qdata), total: list.length, page, size } }
    if (path === '/questions' && method === 'POST') { const x = mustDemoUser(), q = { id: d.nextId++, author_id: x.id, author: x.username, ...body, is_resolved: 0, accepted_answer_id: null, created_at: new Date().toISOString() }; d.questions.push(q); saveDemo(d); return qdata(q) }
    if ((m = path.match(/^\/questions\/(\d+)$/))) { const q = question(m[1]); if (method === 'GET') return qdata(q); own(q); if (method === 'PUT') Object.assign(q, body); if (method === 'DELETE') { d.questions = d.questions.filter(x => x.id !== q.id); d.answers = d.answers.filter(x => x.question_id !== q.id); d.favorites = d.favorites.filter(x => x.question_id !== q.id) } saveDemo(d); return method === 'DELETE' ? null : qdata(q) }
    if ((m = path.match(/^\/questions\/(\d+)\/answers$/))) { const q = question(m[1]); if (method === 'GET') return d.answers.filter(a => a.question_id === q.id).map(adata); const x = mustDemoUser(), a = { id: d.nextId++, question_id: q.id, author_id: x.id, author: x.username, ...body, comments: [], created_at: new Date().toISOString(), updated_at: new Date().toISOString() }; d.answers.push(a); saveDemo(d); return adata(a) }
    if ((m = path.match(/^\/answers\/(\d+)\/comments$/))) { const a = answer(m[1]); if (method === 'GET') return a.comments || []; const x = mustDemoUser(); const comment = { id: d.nextId++, author_id: x.id, author: x.username, body: String(body.body || '').trim(), created_at: new Date().toISOString() }; if (!comment.body) throw Error('请先写下留言'); (a.comments ||= []).push(comment); saveDemo(d); return comment }
    if ((m = path.match(/^\/answers\/(\d+)$/))) { const a = answer(m[1]); own(a); if (method === 'PUT') { Object.assign(a, body, { updated_at: new Date().toISOString() }) } else { d.answers = d.answers.filter(x => x.id !== a.id); d.likes = d.likes.filter(x => x.answer_id !== a.id); for (const q of d.questions) if (q.accepted_answer_id === a.id) { q.accepted_answer_id = null; q.is_resolved = 0 } } saveDemo(d); return method === 'DELETE' ? null : adata(a) }
    if ((m = path.match(/^\/questions\/(\d+)\/accept\/(\d+)$/))) { const q = question(m[1]), a = answer(m[2]); own(q); if (a.question_id !== q.id) throw Error('回答不属于该问题'); q.accepted_answer_id = a.id; q.is_resolved = 1; saveDemo(d); return qdata(q) }
    if ((m = path.match(/^\/questions\/(\d+)\/resolve$/))) { const q = question(m[1]); own(q); q.is_resolved = 1; saveDemo(d); return qdata(q) }
    if ((m = path.match(/^\/questions\/(\d+)\/favorite$/))) { question(m[1]); const x = mustDemoUser(), i = d.favorites.findIndex(a => a.user_id === x.id && a.question_id === +m[1]); if (i >= 0) d.favorites.splice(i, 1); else d.favorites.push({ user_id: x.id, question_id: +m[1] }); saveDemo(d); return { favorited: i < 0 } }
    if ((m = path.match(/^\/answers\/(\d+)\/favorite$/))) { answer(m[1]); const x = mustDemoUser(); d.answer_favorites ||= []; const i = d.answer_favorites.findIndex(a => a.user_id === x.id && a.answer_id === +m[1]); if (i >= 0) d.answer_favorites.splice(i, 1); else d.answer_favorites.push({ user_id: x.id, answer_id: +m[1] }); saveDemo(d); return { favorited: i < 0 } }
    if (path === '/me/answer-favorites') { const x = mustDemoUser(); d.answer_favorites ||= []; return d.answer_favorites.filter(a => a.user_id === x.id).map(a => adata(answer(a.answer_id))) }
    if ((m = path.match(/^\/answers\/(\d+)\/like$/))) { answer(m[1]); const x = mustDemoUser(), i = d.likes.findIndex(a => a.user_id === x.id && a.answer_id === +m[1]); if (i >= 0) d.likes.splice(i, 1); else d.likes.push({ user_id: x.id, answer_id: +m[1] }); saveDemo(d); return { liked: i < 0 } }
    throw Error('未知操作：' + method + ' ' + path);
}
async function api(path, method = 'GET', body) { return state.mode === 'live' ? liveRequest(path, method, body) : demoApi(path, method, body) }
async function safe(fn) { try { await fn() } catch (e) { notify(e.message || '操作失败') } }
function categories() { const selected = state.category || '全部'; $('#categoryNav').innerHTML = CATEGORIES.map(c => `<a class="category-link ${selected === c ? 'active' : ''}" href="#home" data-cat="${esc(c)}"><span class="category-label"><span class="category-icon" aria-hidden="true">${CATEGORY_ICONS[c] || '💬'}</span>${esc(c)}</span><span>›</span></a>`).join(''); document.querySelectorAll('[data-cat]').forEach(a => a.onclick = () => { state.category = a.dataset.cat === '全部' ? '' : a.dataset.cat; state.page = 1; render() }) }
function setActive(route) { document.querySelectorAll('.desktop-nav a,.mobile-nav a').forEach(a => a.classList.toggle('active', a.getAttribute('href') === '#' + route)) }
function card(q, personal = false) { const answers = q.answer_count || 0; const status = q.is_resolved ? '已解决' : answers ? `${answers} 个回答` : '等待回答'; return `<article class="question-card"><div class="question-top"><a class="question-title" href="#question/${q.id}">${esc(q.title)}</a><span class="tag ${q.is_resolved ? 'resolved' : ''}">${CATEGORY_ICONS[q.category] || '💬'} ${esc(q.category)}</span></div><p>${esc(q.body)}</p><div class="meta"><span>${esc(q.author)}</span><span>·</span><span class="question-status">${status}</span><span>·</span><span>${esc(q.created_at?.slice(0, 10) || '')}</span></div>${personal ? `<div class="actions"><button class="action" data-edit-q="${q.id}">编辑问题</button><button class="action danger" data-delete-q="${q.id}">删除问题</button></div>` : ''}</article>` }
async function renderHome() { categories(); $('#view').innerHTML = `<div class="panel"><div class="section-head"><div><h2>发现问题</h2><p>从大家正在讨论的话题开始</p></div><a class="primary-link" href="#ask">＋ 提问</a></div><div class="search-row"><input id="search" placeholder="搜索课程、选课、校园生活…" value="${esc(state.q)}"><select id="categorySelect">${CATEGORIES.map(c => `<option value="${c === '全部' ? '' : esc(c)}" ${state.category === (c === '全部' ? '' : c) ? 'selected' : ''}>${esc(c)}</option>`).join('')}</select><select id="sort"><option value="newest">最新发布</option><option value="most_answered">回答最多</option><option value="hot">热门讨论</option><option value="oldest">最早发布</option></select><button class="primary solid" id="searchButton">搜索</button></div></div><div id="results"></div>`; $('#sort').value = state.sort; $('#searchButton').onclick = () => { state.q = $('#search').value.trim(); state.category = $('#categorySelect').value; state.sort = $('#sort').value; state.page = 1; renderHome() }; $('#search').onkeydown = e => { if (e.key === 'Enter') $('#searchButton').click() }; const p = new URLSearchParams({ q: state.q, category: state.category, sort: state.sort, page: state.page, size: 10 }); const data = await api('/questions?' + p); $('#results').innerHTML = `<div class="count">共 ${data.total} 个问题</div>${data.items.length ? data.items.map(q => card(q)).join('') : '<div class="empty"><div class="symbol">⌕</div>没有找到相关问题，试试其他关键词。</div>'}<div class="pagination"><button id="prev" ${state.page === 1 ? 'disabled' : ''}>上一页</button><span>第 ${state.page} / ${Math.max(1, Math.ceil(data.total / 10))} 页</span><button id="next" ${state.page * 10 >= data.total ? 'disabled' : ''}>下一页</button></div>`; $('#prev').onclick = () => { state.page--; renderHome() }; $('#next').onclick = () => { state.page++; renderHome() } }
async function renderAsk() { if (!requireLogin(() => location.hash = '#ask')) return; $('#view').innerHTML = `<div class="panel"><h2>提出你的问题</h2><p class="muted">描述清楚背景，更容易得到有帮助的回答。</p><form id="askForm" class="form-stack"><label>问题标题<input name="title" required minlength="3" maxlength="200" placeholder="用一句话概括你的问题"></label><label>选择分类<select name="category">${CATEGORIES.slice(1).map(c => `<option>${esc(c)}</option>`).join('')}</select></label><label>详细描述<textarea name="body" required placeholder="你已经尝试了什么？希望得到哪方面的帮助？"></textarea></label><button class="primary solid" type="submit">发布问题</button></form></div>`; $('#askForm').onsubmit = e => { e.preventDefault(); safe(async () => { const f = new FormData(e.target); const q = await api('/questions', 'POST', { title: f.get('title').trim(), category: f.get('category'), body: f.get('body').trim() }); location.hash = '#question/' + q.id; notify('发布成功') }) } }
async function renderQuestion(id) { const [q, answers] = await Promise.all([api('/questions/' + id), api('/questions/' + id + '/answers')]); const mine = currentUser()?.id === q.author_id; $('#view').innerHTML = `<a class="back" href="#home">← 返回问题列表</a><article class="detail-card"><div class="row"><span class="tag">${esc(q.category)}</span>${q.is_resolved ? '<span class="tag resolved">已解决</span>' : ''}</div><h2 style="margin-top:14px">${esc(q.title)}</h2><div class="meta">${esc(q.author)} · ${esc(q.created_at?.slice(0, 10) || '')} · ${answers.length} 个回答</div><div class="detail-body">${esc(q.body)}</div><div class="actions"><button class="action" id="fav">☆ 收藏</button>${mine ? `<button class="action" data-edit-q="${q.id}">编辑</button><button class="action danger" data-delete-q="${q.id}">删除</button>${!q.is_resolved ? `<button class="action" id="resolve">标记已解决</button>` : ''}` : ''}</div></article><div class="panel" style="margin-top:16px"><h3>${answers.length} 个回答</h3><p class="muted">同学经验仅供参考。涉及学分、奖学金、毕业和办事流程时，请核对学校最新官方通知。</p>${answers.length ? answers.map(a => `<article id="answer-${a.id}" class="reply-card ${q.accepted_answer_id === a.id ? 'accepted' : ''}"><div class="meta">${esc(a.author)} · ${esc(a.created_at?.slice(0, 10) || '')} ${q.accepted_answer_id === a.id ? '· ✓ 已采纳' : ''}</div><p>${esc(a.body)}</p>${sourceHtml(a)}<div class="actions"><button class="action" data-answer-like="${a.id}">♡ ${a.likes || 0}</button>${mine && q.accepted_answer_id !== a.id ? `<button class="action" data-accept="${a.id}">采纳回答</button>` : ''}${currentUser()?.id === a.author_id ? `<button class="action" data-edit-a="${a.id}">编辑</button><button class="action danger" data-delete-a="${a.id}">删除</button>` : ''}</div></article>`).join('') : '<p class="muted">还没有回答，来写第一个回答吧。</p>'}<form id="replyForm"><textarea class="reply-box" name="body" required placeholder="分享你的经验或建议…"></textarea><div class="source-fields"><label>来源名称（可选）<input name="source_name" maxlength="120" placeholder="如：学校教务处通知"></label><label>来源链接（可选）<input name="source_url" type="url" placeholder="https://…"></label><label>适用范围（可选）<input name="applicable_scope" maxlength="120" placeholder="如：2026级本科生、海淀校区"></label><label>信息日期（可选）<input name="information_updated_at" type="date"></label></div><div class="actions"><button class="primary solid" type="submit">提交回答</button></div></form></div>`; $('#fav').onclick = () => safe(async () => { if (!requireLogin(() => renderQuestion(id))) return; const x = await api('/questions/' + id + '/favorite', 'POST'); notify(x.favorited ? '已加入收藏' : '已取消收藏') }); if ($('#resolve')) $('#resolve').onclick = () => safe(async () => { await api('/questions/' + id + '/resolve', 'POST'); renderQuestion(id) }); $('#replyForm').onsubmit = e => { e.preventDefault(); if (!requireLogin(() => renderQuestion(id))) return; safe(async () => { await api('/questions/' + id + '/answers', 'POST', answerPayload(new FormData(e.target))); renderQuestion(id) }) }; document.querySelectorAll('[data-answer-like]').forEach(b => b.onclick = () => safe(async () => { if (!requireLogin(() => renderQuestion(id))) return; await api('/answers/' + b.dataset.answerLike + '/like', 'POST'); renderQuestion(id) })); document.querySelectorAll('[data-accept]').forEach(b => b.onclick = () => safe(async () => { await api('/questions/' + id + '/accept/' + b.dataset.accept, 'POST'); renderQuestion(id) })); document.querySelectorAll('[data-edit-a]').forEach(b => b.onclick = () => safe(async () => { const a = answers.find(x => x.id === +b.dataset.editA), body = prompt('编辑回答', a.body); if (body === null) return; await api('/answers/' + a.id, 'PUT', { body: body.trim(), source_name: a.source_name || null, source_url: a.source_url || null, applicable_scope: a.applicable_scope || null, information_updated_at: a.information_updated_at || null }); renderQuestion(id) })); document.querySelectorAll('[data-delete-a]').forEach(b => b.onclick = () => safe(async () => { if (!confirm('确定删除这条回答吗？')) return; await api('/answers/' + b.dataset.deleteA, 'DELETE'); renderQuestion(id) })); bindQuestionActions() }
function answerPayload(f) { return { body: String(f.get('body') || '').trim(), source_name: String(f.get('source_name') || '').trim() || null, source_url: String(f.get('source_url') || '').trim() || null, applicable_scope: String(f.get('applicable_scope') || '').trim() || null, information_updated_at: String(f.get('information_updated_at') || '').trim() || null } }
function bindQuestionActions() { document.querySelectorAll('[data-edit-q]').forEach(b => b.onclick = () => safe(async () => { const id = +b.dataset.editQ, q = await api('/questions/' + id), title = prompt('编辑问题标题', q.title); if (title === null) return; const body = prompt('编辑问题内容', q.body); if (body === null) return; await api('/questions/' + id, 'PUT', { title: title.trim(), body: body.trim(), category: q.category }); location.hash = '#question/' + id; render() })); document.querySelectorAll('[data-delete-q]').forEach(b => b.onclick = () => safe(async () => { if (!confirm('确定删除问题及全部回答吗？')) return; await api('/questions/' + b.dataset.deleteQ, 'DELETE'); location.hash = '#mine'; render() })) }
async function renderSaved() { if (!requireLogin(() => location.hash = '#saved')) return; const questions = await api('/me/favorites'); const answers = await api('/me/answer-favorites'); const answerHtml = answers.length ? answers.map(a => `<article class="saved-answer-card"><div class="saved-kind">🔖 收藏的回答</div><div class="saved-question-context"><span>问题</span><a href="#question/${a.question_id}" data-jump-answer="${a.answer_id}">${esc(a.question_title || '对应问题')}</a></div><div class="saved-answer-label">回答</div><p class="saved-answer-body">${esc(a.body)}</p><div class="meta">回答者：${esc(a.author || '')} · <a class="detail-answer-link" href="#question/${a.question_id}" data-jump-answer="${a.answer_id}">查看详细回答 →</a></div></article>`).join('') : '<div class="empty">还没有收藏回答。</div>'; $('#view').innerHTML = `<div class="panel"><h2>我的收藏</h2><p class="muted">问题和回答分开保存，查找更清楚。</p></div><section class="saved-section"><div class="section-head"><h3>⭐ 收藏的问题</h3><span class="muted">${questions.length} 条</span></div>${questions.length ? questions.map(q => `<div class="saved-question-item"><span class="saved-star">★</span>${card(q)}</div>`).join('') : '<div class="empty">还没有收藏问题。</div>'}</section><section class="saved-section"><div class="section-head"><h3>🔖 收藏的回答</h3><span class="muted">${answers.length} 条</span></div>${answerHtml}</section>` }
async function renderMine() {
    if (!requireLogin(() => location.hash = '#mine')) return;
    const u = await api('/me'), items = [];
    for (let p = 1; p <= 30; p++) { const d = await api('/questions?' + new URLSearchParams({ page: p, size: 100 })); items.push(...d.items.filter(q => q.author_id === u.id)); if (p * 100 >= d.total) break }
    const saved = await api('/me/favorites');
    const all = [];
    for (const q of items) { const answers = await api('/questions/' + q.id + '/answers'); all.push(...answers.filter(a => a.author_id === u.id).map(a => ({ ...a, question_title: q.title }))) }
    const avatar = u.avatar || (u.username || '问').slice(0, 1);
    $('#view').innerHTML = `<section class="profile-hero"><div class="profile-overlay"><div class="profile-avatar">${esc(avatar)}</div><div><div class="profile-kicker">民大问答 · 个人空间</div><h2>${esc(u.username)}</h2><p>在这里整理自己的提问、回答和收藏。</p></div><div class="profile-tools"><button class="action" id="editProfile">编辑资料</button><button class="action profile-logout" id="logout">退出登录</button></div></div></section><div class="profile-stats"><button data-profile-tab="questions"><strong>${items.length}</strong><span>我的提问</span></button><button data-profile-tab="answers"><strong>${all.length}</strong><span>我的回答</span></button><button data-profile-tab="saved"><strong>${saved.length}</strong><span>我的收藏</span></button></div><div class="panel profile-section" id="profileContent"></div>`;
    const renderTab = tab => { const content = tab === 'questions' ? (items.length ? items.map(q => card(q, true)).join('') : '<div class="empty">还没有提问，先把第一个问题写下来吧。<a href="#ask">去提问 →</a></div>') : tab === 'saved' ? (saved.length ? saved.map(q => card(q)).join('') : '<div class="empty">还没有收藏，去发现一个值得留下的问题吧。</div>') : (all.length ? all.map(a => `<article class="reply-card"><div class="meta">回答于：${esc(a.question_title)} · ${esc(a.created_at?.slice(0, 10) || '')}</div><p>${esc(a.body)}</p>${sourceHtml(a)}</article>`).join('') : '<div class="empty">还没有回答，去看看有没有同学正在等待帮助吧。</div>'); $('#profileContent').innerHTML = `<div class="section-head"><div><h2>${tab === 'questions' ? '我的提问' : tab === 'saved' ? '我的收藏' : '我的回答'}</h2><p>${tab === 'questions' ? '看看哪些问题正在等待新的回答' : tab === 'saved' ? '把以后还会用到的问题留在这里' : '你分享过的经验都会显示在这里'}</p></div>${tab === 'questions' ? '<a class="primary-link" href="#ask">＋ 再问一个</a>' : ''}</div>${content}`; if (tab === 'questions') bindQuestionActions() };
    document.querySelectorAll('[data-profile-tab]').forEach(button => button.onclick = () => renderTab(button.dataset.profileTab));
    renderTab('questions');
    let selectedAvatar = u.avatar || '📚';
    $('#editProfile').onclick = () => { $('#profileNameInput').value = u.username || ''; selectedAvatar = u.avatar || '📚'; document.querySelectorAll('[data-avatar]').forEach(button => button.classList.toggle('selected', button.dataset.avatar === selectedAvatar)); $('#profileEditor').hidden = false };
    $('#cancelProfile').onclick = () => { $('#profileEditor').hidden = true };
    document.querySelectorAll('[data-avatar]').forEach(button => button.onclick = () => { selectedAvatar = button.dataset.avatar; document.querySelectorAll('[data-avatar]').forEach(item => item.classList.toggle('selected', item === button)) });
    $('#saveProfile').onclick = () => { const name = $('#profileNameInput').value.trim(); if (name.length < 3) { notify('用户名至少需要 3 个字符'); return } safe(async () => { const updated = state.mode === 'live' ? await api('/me', 'PATCH', { username: name, avatar: selectedAvatar }) : { id: u.id, username: name, avatar: selectedAvatar }; setUser(updated); $('#profileEditor').hidden = true; notify('个人资料已更新'); render() }) };
    $('#logout').onclick = logout;
}
async function render() { const route = location.hash.slice(1) || 'home'; const page = route.split('/')[0]; document.body.className = page === 'home' ? 'page-home' : `page-${page}`; setActive(page); window.scrollTo({ top: 0, behavior: 'instant' }); try { if (route.startsWith('question/')) await renderQuestion(+route.split('/')[1]); else if (route === 'ask') await renderAsk(); else if (route === 'saved') await renderSaved(); else if (route === 'mine') await renderMine(); else await renderHome() } catch (e) { $('#view').innerHTML = '<div class="empty">页面暂时无法加载。<a href="#home">返回首页</a></div>'; notify(e.message) } }
function logout() { localStorage.removeItem('muc_qa_token'); localStorage.removeItem('muc_qa_user'); renderHeader(); location.hash = '#home'; render() }
$('#authButton').onclick = () => currentUser() ? logout() : openAuth();
document.querySelectorAll('[data-close]').forEach(b => b.onclick = closeAuth);
$('#loginTab').onclick = () => setAuthKind('login'); $('#registerTab').onclick = () => setAuthKind('register');
$('#authForm').onsubmit = e => { e.preventDefault(); safe(async () => { const f = new FormData(e.target), payload = { username: f.get('username').trim(), password: f.get('password') }; if (state.mode === 'live' && authKind === 'register') { await api('/auth/register', 'POST', { ...payload, email: f.get('email').trim() }); setAuthKind('login'); notify('注册成功，请登录'); return } const result = await api('/auth/login', 'POST', payload); localStorage.setItem('muc_qa_token', result.access_token); setUser(result.user); $('#modal').hidden = true; const next = afterAuth; afterAuth = null; if (next) next(); else render() }) };
document.addEventListener('click', e => { const button = e.target.closest('[data-comment]'); if (!button) return; if (!requireLogin(() => render())) return; const body = prompt('写下你的留言或追问'); if (body === null) return; safe(async () => { await api('/answers/' + button.dataset.comment + '/comments', 'POST', { body: body.trim() }); render() }) });
window.addEventListener('hashchange', render);
(async () => { if (['localhost', '127.0.0.1'].includes(location.hostname)) { try { const r = await fetch(API + '/health', { signal: AbortSignal.timeout(1500) }); state.mode = r.ok ? 'live' : 'demo' } catch { state.mode = 'demo' } } else state.mode = 'demo'; if (state.mode === 'demo') { if (localStorage.getItem('muc_qa_token') !== 'demo') { localStorage.removeItem('muc_qa_token'); localStorage.removeItem('muc_qa_user') } notify('当前为个人演示模式：数据只保存在你的浏览器中，其他同学看不到。') } else if (localStorage.getItem('muc_qa_token') === 'demo') { localStorage.removeItem('muc_qa_token'); localStorage.removeItem('muc_qa_user') } renderHeader(); render() })();
function showGuideIfNeeded() {
    const guide = $('#guide');
    if (!guide) return;
    const steps = [
        { icon: '🌿', title: '先从“发现”开始', text: '搜索课程、选课、宿舍和校园生活问题，先看看有没有同学分享过经验。', demo: '<strong>发现：</strong>输入“选课”或“图书馆”，再点“找答案”。' },
        { icon: '✍️', title: '找不到就自己问', text: '点击“提问”，写清楚背景、年级或校区，问题越具体，越容易得到有用回答。', demo: '<strong>提问：</strong>标题 + 分类 + 详细描述，发布后会进入问题详情。', route: '#ask' },
        { icon: '💬', title: '回答和留言一起交流', text: '可以回答问题，也可以在回答下面留言追问，把一条经验聊得更清楚。', demo: '<strong>详情页：</strong>查看回答、点赞、采纳，并在回答下留言。' },
        { icon: '⭐', title: '收藏值得回看的内容', text: '遇到以后还会用到的问题，可以收藏起来，在“收藏”里快速找回。', demo: '<strong>收藏：</strong>把有用的问题留下来，下次不用重新搜索。', route: '#saved' },
        { icon: '🧭', title: '最后去“我的”看看', text: '这里可以查看自己发布的问题、管理内容，也能退出当前账号。', demo: '<strong>我的：</strong>管理自己的提问和回答。', route: '#mine' }
    ];
    let step = 0;
    const closeGuide = () => { guide.hidden = true; localStorage.setItem('muc_qa_seen_guide', '1') };
    const renderGuide = () => {
        const item = steps[step];
        $('#guideStepLabel').textContent = `第 ${step + 1} / ${steps.length} 步`;
        $('#guideProgress').style.width = `${((step + 1) / steps.length) * 100}%`;
        $('#guideIcon').textContent = item.icon;
        $('#guideTitle').textContent = item.title;
        $('#guideText').textContent = item.text;
        $('#guideDemo').innerHTML = item.demo;
        $('#guidePrev').style.display = step ? 'inline-block' : 'none';
        $('#guideNext').textContent = step === steps.length - 1 ? '开始体验' : '下一步';
    };
    $('#skipGuide').onclick = closeGuide;
    $('#guidePrev').onclick = () => { step = Math.max(0, step - 1); renderGuide() };
    $('#guideNext').onclick = () => { const item = steps[step]; if (step === steps.length - 1) { closeGuide(); return } step += 1; renderGuide(); if (item.route && currentUser()) { guide.hidden = true; location.hash = item.route } };
    renderGuide();
    if (!localStorage.getItem('muc_qa_seen_guide')) guide.hidden = false;
}

showGuideIfNeeded();









