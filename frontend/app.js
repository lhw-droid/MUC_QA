/*
 * MUC_QA 前端（与 backend/app/api/v1 的契约保持一致）。
 *
 * 参数约定（以后端为准）：
 *   GET  /questions?q=&category=<slug>&sort=&page=&page_size=
 *   GET  /search?q=&type=all|question|answer&page=&page_size=
 *   GET  /questions/{id}/answers?page=&page_size=
 *   POST /questions {title, content, category_slug, tags}
 *   PATCH/DELETE /questions/{id}          POST/DELETE /questions/{id}/solve
 *   POST /questions/{id}/accept {answer_id}   DELETE /questions/{id}/accept
 *   PUT/DELETE /questions/{id}/like        PUT/DELETE /questions/{id}/favorite
 *   POST /questions/{id}/answers {content} PATCH/DELETE /answers/{id}
 *   PUT/DELETE /answers/{id}/like          PUT/DELETE /answers/{id}/favorite
 *   GET  /me/favorites?target_type=&page=&page_size=
 *   GET  /users/{id}/questions?page=&page_size=&sort=
 *
 * 注意：问题/回答列表接口返回摘要（content_preview），详情页需要逐条请求
 * /answers/{id} 才能拿到完整正文与点赞状态。
 */
const API = window.MUC_QA_API
  || (location.port === '5500'
    ? `http://${location.hostname}:8000/api/v1`
    : localStorage.getItem('muc_qa_api') || 'http://127.0.0.1:8000/api/v1');
const PAGE_SIZE = 10;
const ANSWER_PAGE_SIZE = 10;

const FALLBACK_CATEGORIES = [
  { id: 1, slug: 'course-study', name: '课程学习' },
  { id: 2, slug: 'course-selection', name: '选课经验' },
  { id: 3, slug: 'exam-prep', name: '考试复习' },
  { id: 4, slug: 'campus-life', name: '校园生活' },
  { id: 5, slug: 'admin-process', name: '办事流程' },
  { id: 6, slug: 'career', name: '实习就业' },
  { id: 7, slug: 'clubs', name: '社团活动' },
  { id: 8, slug: 'resources', name: '资源分享' },
  { id: 9, slug: 'others', name: '其他' },
];

const SORTS = [
  ['newest', '最新发布'],
  ['oldest', '最早发布'],
  ['most_answers', '回答最多'],
  ['most_views', '浏览最多'],
  ['most_likes', '点赞最多'],
  ['hottest', '热门讨论'],
];

/* 个人演示模式使用的题库；仅在检测不到后端时启用。 */
const DEMO_TOPICS = {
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
  实习就业: ['实习简历怎么写', '没有实习经历怎么办', '招聘信息怎么辨别', '实习与上课冲突怎么办', '面试怎么介绍项目', '就业协议要注意什么', '保研材料如何整理', '考研和求职如何兼顾', '怎样向学长学姐请教', '毕业论文和实习如何安排'],
};

const DEMO_CATEGORY_SLUGS = {
  学分与毕业: 'course-study',
  奖助评优: 'admin-process',
  学习: 'course-study',
  选课: 'course-selection',
  考试: 'exam-prep',
  图书馆: 'resources',
  校园卡: 'campus-life',
  宿舍: 'campus-life',
  食堂: 'campus-life',
  校园网络: 'resources',
  办事流程: 'admin-process',
  实习就业: 'career',
};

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

const DEMO_REFERENCES = [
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

const state = {
  mode: 'checking',
  page: 1,
  q: '',
  category: '',
  sort: 'newest',
  searchType: 'all',
  answerPage: 1,
  answerSort: 'oldest',
  currentQuestion: null,
  favoriteType: 'question',
  favoritePage: 1,
  minePage: 1,
  mineType: 'questions',
  categories: FALLBACK_CATEGORIES.slice(),
  me: null,
};

let authKind = 'login';
let afterAuth = null;

const $ = (selector, root = document) => root.querySelector(selector);
const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));

const esc = (value) =>
  String(value ?? '').replace(/[&<>"']/g, (char) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[char]));

const preview = (text, length = 120) => {
  const value = String(text ?? '').trim().replace(/\r\n/g, '\n');
  return value.length <= length ? value : `${value.slice(0, length)}…`;
};

const dateText = (iso) => (iso ? String(iso).slice(0, 10) : '');
const authorName = (author) => (author ? (author.nickname || author.username || '匿名') : '匿名');

function token() {
  return localStorage.getItem('muc_qa_token');
}

function currentUser() {
  try {
    return JSON.parse(localStorage.getItem('muc_qa_user') || 'null');
  } catch {
    return null;
  }
}

function setSession(result) {
  if (!result || !result.access_token) return;
  localStorage.setItem('muc_qa_token', result.access_token);
  localStorage.setItem('muc_qa_user', JSON.stringify(result.user || null));
  state.me = result.user || null;
}

function clearSession() {
  localStorage.removeItem('muc_qa_token');
  localStorage.removeItem('muc_qa_user');
  state.me = null;
}

function notify(message) {
  const node = $('#notice');
  node.textContent = message;
  window.setTimeout(() => {
    if (node.textContent === message) node.textContent = '';
  }, 5000);
}

function renderHeader() {
  const user = currentUser();
  $('#authButton').textContent = user ? `${user.nickname || user.username} · 退出` : '登录 / 注册';
  $('#mode').textContent = state.mode === 'demo' ? '个人演示' : '连接后端';
  $('#mode').classList.toggle('live', state.mode === 'live');
}

async function safe(fn, errorSelector) {
  try {
    const target = errorSelector ? $(errorSelector) : null;
    if (target) {
      target.hidden = true;
      target.textContent = '';
    }
    await fn();
  } catch (error) {
    const message = error && error.message ? error.message : '操作失败';
    if (errorSelector && $(errorSelector)) {
      const node = $(errorSelector);
      node.textContent = message;
      node.hidden = false;
    }
    notify(message);
  }
}

function requireLogin(next) {
  if (currentUser()) return true;
  afterAuth = next;
  openAuth('login');
  return false;
}

/* HTTP 层--------------------------------------------------------------- */

function errorMessage(status, data) {
  const body = data && data.error ? data.error : null;
  if (body && body.message) {
    const details = Array.isArray(body.details)
      ? '：' + body.details.map((item) => item.message || '').filter(Boolean).join('；')
      : '';
    return `${body.message}${details}`;
  }
  if (data && typeof data.detail === 'string') return data.detail;
  if (data && data.detail && data.detail.message) return data.detail.message;
  return `请求失败（HTTP ${status}）`;
}

async function request(path, method = 'GET', body) {
  const headers = { 'Content-Type': 'application/json' };
  if (token()) headers.Authorization = `Bearer ${token()}`;
  const response = await fetch(API + path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return null;

  const text = await response.text();
  let data = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }
  if (!response.ok) {
    if (response.status === 401) clearSession();
    throw new Error(errorMessage(response.status, data));
  }
  return data;
}

async function api(path, method = 'GET', body) {
  return state.mode === 'live' ? request(path, method, body) : demoApi(path, method, body);
}

async function loadCategories() {
  try {
    const list = await api('/categories');
    if (Array.isArray(list) && list.length) {
      state.categories = list;
    }
  } catch {
    if (!state.categories.length) state.categories = FALLBACK_CATEGORIES.slice();
  }
}

/* 渲染工具--------------------------------------------------------------- */

function filterCategoryOptions(selected) {
  const options = state.categories
    .map((category) => `<option value="${esc(category.slug)}" ${category.slug === selected ? 'selected' : ''}>${esc(category.name)}</option>`)
    .join('');
  return `<option value="" ${selected ? '' : 'selected'}>全部分类</option>${options}`;
}

function formCategoryOptions(selected) {
  const hasSelected = state.categories.some((category) => category.slug === selected);
  const placeholder = `<option value="" disabled ${hasSelected ? '' : 'selected'}>请选择分类</option>`;
  const options = state.categories
    .map((category) => `<option value="${esc(category.slug)}" ${hasSelected && category.slug === selected ? 'selected' : ''}>${esc(category.name)}</option>`)
    .join('');
  return placeholder + options;
}

function sortOptions(selected) {
  return SORTS.map(([value, label]) => `<option value="${value}" ${value === selected ? 'selected' : ''}>${label}</option>`).join('');
}

function searchTypeOptions() {
  return [['all', '全部内容'], ['question', '只看问题'], ['answer', '只看回答']]
    .map(([value, label]) => `<option value="${value}" ${state.searchType === value ? 'selected' : ''}>${label}</option>`)
    .join('');
}

function pagerHtml(page) {
  const pages = Math.max(1, page.pages || 1);
  const current = Math.min(Math.max(1, page.page || 1), pages);
  return `<div class="pagination">
    <button data-page="${current - 1}" ${current <= 1 ? 'disabled' : ''}>上一页</button>
    <span>第 ${current} / ${pages} 页 · 共 ${page.total || 0} 条</span>
    <button data-page="${current + 1}" ${current >= pages ? 'disabled' : ''}>下一页</button>
  </div>`;
}

function bindPager(root, handler) {
  $$('[data-page]', root).forEach((button) => {
    if (button.disabled) return;
    button.onclick = () => handler(Number(button.dataset.page));
  });
}

function questionCard(question, personal = false) {
  const categoryName = question.category ? question.category.name : '未分类';
  const tag = question.is_solved
    ? '<span class="tag resolved">已解决</span>'
    : `<span class="tag">${esc(categoryName)}</span>`;
  const tags = (question.tags || [])
    .slice(0, 4)
    .map((name) => `<span class="tag-chip">#${esc(name)}</span>`)
    .join('');
  return `<article class="question-card">
    <div class="question-top">
      <a class="question-title" href="#question/${question.id}">${esc(question.title)}</a>
      ${tag}
    </div>
    <p>${esc(question.content_preview || '')}</p>
    ${tags ? `<div class="tag-list">${tags}</div>` : ''}
    <div class="meta">
      <span>${esc(authorName(question.author))}</span><span>·</span>
      <span>${question.answers_count || 0} 个回答</span><span>·</span>
      <span>${question.views_count || 0} 浏览</span><span>·</span>
      <span>${dateText(question.created_at)}</span>
    </div>
    ${personal ? `<div class="actions">
      <button class="action" data-edit-q="${question.id}">编辑问题</button>
      <button class="action danger" data-delete-q="${question.id}">删除问题</button>
    </div>` : ''}
  </article>`;
}

function answerResultCard(answer) {
  return `<article class="answer-card">
    <div class="meta">
      <span>回答</span><span>·</span>
      <span>${esc(authorName(answer.author))}</span><span>·</span>
      <span>${answer.likes_count || 0} 赞</span><span>·</span>
      <span>${dateText(answer.created_at)}</span>
    </div>
    <p>${esc(answer.content_preview || '')}</p>
    <div class="actions">
      <a class="action" href="#question/${answer.question_id}/answer/${answer.id}">查看详细回答 →</a>
    </div>
  </article>`;
}

/* 首页/搜索--------------------------------------------------------------- */

function renderCategoryNav() {
  const nav = $('#categoryNav');
  if (!nav) return;
  const items = [{ slug: '', name: '全部' }, ...state.categories];
  nav.innerHTML = items.map((category) => {
    const slug = category.slug || '';
    return `<a class="category-link ${slug === state.category ? 'active' : ''}" href="#home" data-cat="${esc(slug)}"><span>${esc(category.name || '全部')}</span><span>›</span></a>`;
  }).join('');
  $$('[data-cat]', nav).forEach((link) => {
    link.onclick = (event) => {
      event.preventDefault();
      state.category = link.dataset.cat;
      state.q = '';
      state.page = 1;
      if (location.hash === '#home' || location.hash === '') renderHome();
      else location.hash = '#home';
    };
  });
}

function applyHomeFilters() {
  state.q = String($('#search').value || '').trim();
  if ($('#categorySelect')) state.category = $('#categorySelect').value;
  if ($('#sort')) state.sort = $('#sort').value;
  if ($('#searchType')) state.searchType = $('#searchType').value;
  state.page = 1;
  renderHome();
}

async function renderHome() {
  await loadCategories();
  renderCategoryNav();
  const searching = Boolean(state.q.trim());
  const controls = searching
    ? `<select id="searchType">${searchTypeOptions()}</select>
       <button class="primary solid" id="searchButton">搜索</button>
       <button class="action" id="clearSearch">清除关键词</button>`
    : `<select id="categorySelect">${filterCategoryOptions(state.category)}</select>
       <select id="sort">${sortOptions(state.sort)}</select>
       <button class="primary solid" id="searchButton">搜索</button>`;

  $('#view').innerHTML = `
    <div class="panel">
      <div class="section-head">
        <div>
          <h2>${searching ? '搜索结果' : '发现问题'}</h2>
          <p>${searching ? `关键词：${esc(state.q)}` : '从大家正在讨论的话题开始'}</p>
        </div>
        ${searching ? '' : '<a class="primary-link" href="#ask">＋ 提问</a>'}
      </div>
      <div class="search-row">
        <input id="search" maxlength="100" placeholder="搜索课程、选课、校园生活…" value="${esc(state.q)}">
        ${controls}
      </div>
      ${searching ? '<p class="search-hint">搜索使用 <b>/search</b> 接口，问题与回答一起检索；分类和排序仅在浏览模式生效。</p>' : ''}
    </div>
    <div id="results"></div>`;

  $('#searchButton').onclick = applyHomeFilters;
  $('#search').onkeydown = (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      applyHomeFilters();
    }
  };
  if ($('#clearSearch')) {
    $('#clearSearch').onclick = () => {
      state.q = '';
      state.page = 1;
      renderHome();
    };
  }
  if ($('#categorySelect')) {
    $('#categorySelect').onchange = (event) => {
      state.category = event.target.value;
      state.page = 1;
      renderHome();
    };
  }
  if ($('#sort')) {
    $('#sort').onchange = (event) => {
      state.sort = event.target.value;
      state.page = 1;
      renderHome();
    };
  }
  if ($('#searchType')) {
    $('#searchType').onchange = applyHomeFilters;
  }

  const results = $('#results');
  results.innerHTML = '<div class="empty">正在加载…</div>';

  if (searching) {
    const params = new URLSearchParams({
      q: state.q,
      type: state.searchType,
      page: String(state.page),
      page_size: String(PAGE_SIZE),
    });
    const data = await api('/search?' + params.toString());
    const questionsPage = data.questions || { items: [], total: 0, page: 1, pages: 0 };
    const answersPage = data.answers || { items: [], total: 0, page: 1, pages: 0 };

    let html = '';
    if (state.searchType !== 'answer') {
      html += `<div class="count">问题：共 ${questionsPage.total || 0} 条</div>`;
      html += questionsPage.items.length
        ? questionsPage.items.map((question) => questionCard(question)).join('')
        : '<div class="empty">没有找到相关问题，试试其他关键词。</div>';
    }
    if (state.searchType !== 'question') {
      html += `<div class="section-head section-gap">
        <div><h2>相关回答</h2><p>共 ${answersPage.total || 0} 条</p></div>
      </div>`;
      html += answersPage.items.length
        ? answersPage.items.map((answer) => answerResultCard(answer)).join('')
        : '<div class="empty">没有找到相关回答。</div>';
    }
    html += searchPager(questionsPage, answersPage);
    results.innerHTML = html;
    bindPager(results, (page) => {
      state.page = page;
      renderHome();
    });
    return;
  }

  const params = new URLSearchParams({
    page: String(state.page),
    page_size: String(PAGE_SIZE),
    sort: state.sort,
  });
  if (state.category) params.set('category', state.category);
  const data = await api('/questions?' + params.toString());
  results.innerHTML = `<div class="count">共 ${data.total || 0} 个问题</div>` +
    (data.items && data.items.length
      ? data.items.map((question) => questionCard(question)).join('')
      : '<div class="empty"><div class="symbol">⌕</div>没有找到相关问题，试试其他关键词。</div>') +
    pagerHtml(data);
  bindPager(results, (page) => {
    state.page = page;
    renderHome();
  });
}

function searchPager(questionsPage, answersPage) {
  const pages = Math.max(1, questionsPage.pages || 0, answersPage.pages || 0);
  const current = Math.min(Math.max(1, state.page), pages);
  return `<div class="pagination">
    <button data-page="${current - 1}" ${current <= 1 ? 'disabled' : ''}>上一页</button>
    <span>第 ${current} / ${pages} 页 · 问题 ${questionsPage.total || 0} 条 · 回答 ${answersPage.total || 0} 条</span>
    <button data-page="${current + 1}" ${current >= pages ? 'disabled' : ''}>下一页</button>
  </div>`;
}

/* 问题详情--------------------------------------------------------------- */

function answerExtras(answer) {
  if (state.mode !== 'demo') return '';
  const sources = [
    ['来源', answer.source_name],
    ['适用范围', answer.applicable_scope],
    ['信息日期', answer.information_updated_at],
  ].filter(([, value]) => value);
  const link = /^https?:\/\//i.test(answer.source_url || '')
    ? ` <a href="${esc(answer.source_url)}" target="_blank" rel="noopener noreferrer">查看来源</a>`
    : '';
  const reference = answer.source_name === '同学经验参考' || answer.is_reference;
  const metadata = sources.length || link || reference
    ? `<div class="source-meta">${reference ? '<strong>平台参考内容</strong> · 不能替代学校最新通知或个人判断<br>' : ''}
       ${sources.map(([label, value]) => `${label}：${esc(value)}`).join(' · ')}${link}</div>`
    : '';
  const comments = (answer.comments || []).map((comment) =>
    `<div class="answer-comment"><b>${esc(comment.author)}</b><span>${esc(comment.body)}</span></div>`).join('');
  return `${metadata}<div class="answer-comments">
    <div class="comments-title">同学留言 · 仅演示，保存在当前浏览器</div>${comments}
    <button class="action" type="button" data-act="comment-a" data-id="${answer.id}">留言 / 追问</button>
    <form class="followup-box" data-followup="${answer.id}" hidden>
      <label class="followup-label">追问这条回答<textarea name="content" class="followup-input" maxlength="1000" required></textarea></label>
      <div class="followup-actions">
        <button class="action" type="button" data-cancel-followup>取消</button>
        <button class="primary solid" type="submit">发送追问</button>
      </div>
    </form>
  </div>`;
}

function answerHtml(answer, question, canManageQuestion, canManageAnswer, me, savedAnswers) {
  const accepted = question.accepted_answer_id === answer.id || answer.is_accepted;
  const mine = Boolean(me && answer.author && me.id === answer.author.id);
  return `<article id="answer-${answer.id}" tabindex="-1" class="reply-card ${accepted ? 'accepted' : ''}">
    <div class="meta">${esc(authorName(answer.author))} · ${dateText(answer.created_at)}${accepted ? ' · ✓ 已采纳' : ''}</div>
    <p>${esc(answer.content || answer.content_preview || '')}</p>
    ${answerExtras(answer)}
    <div class="actions">
      <button class="action like-button ${answer.is_liked ? 'liked' : ''}" aria-pressed="${Boolean(answer.is_liked)}" data-act="like-a" data-id="${answer.id}">👍 ${answer.is_liked ? '已点赞' : '有帮助'} · ${answer.likes_count || 0}</button>
      <button class="action answer-fav-button ${savedAnswers.has(answer.id) ? 'saved' : ''}" aria-pressed="${savedAnswers.has(answer.id)}" data-act="fav-a" data-id="${answer.id}">🔖 ${savedAnswers.has(answer.id) ? '已收藏回答' : '收藏回答'}</button>
      ${canManageQuestion && !accepted ? `<button class="action" data-act="accept-a" data-id="${answer.id}">采纳回答</button>` : ''}
      ${canManageAnswer || mine ? `<button class="action" data-act="edit-a" data-id="${answer.id}">编辑</button>
      <button class="action danger" data-act="delete-a" data-id="${answer.id}">删除</button>` : ''}
    </div>
  </article>`;
}

async function editQuestion(id) {
  const question = await api('/questions/' + id);
  const title = prompt('修改标题', question.title);
  if (title === null) return false;
  const content = prompt('修改内容', question.content);
  if (content === null) return false;
  await api('/questions/' + id, 'PATCH', { title: title.trim(), content: content.trim() });
  return true;
}

async function deleteQuestion(id) {
  if (!confirm('确定删除此问题和全部回答吗？')) return false;
  await api('/questions/' + id, 'DELETE');
  return true;
}

async function editAnswer(answer) {
  const content = prompt('编辑回答', answer.content || answer.content_preview || '');
  if (content === null) return false;
  await api('/answers/' + answer.id, 'PATCH', { content: content.trim() });
  return true;
}

async function deleteAnswer(answer) {
  if (!confirm('确定删除这条回答吗？')) return false;
  await api('/answers/' + answer.id, 'DELETE');
  return true;
}

async function getSavedAnswerIds() {
  const ids = new Set();
  if (!currentUser()) return ids;
  for (let page = 1; ; page += 1) {
    const result = await api(`/me/favorites?target_type=answer&page=${page}&page_size=${PAGE_SIZE}`);
    for (const item of result.items) ids.add(item.target_id);
    if (!result.has_next) return ids;
  }
}

async function answerPageForQuestion(id, page) {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(ANSWER_PAGE_SIZE),
    sort: state.answerSort,
  });
  return api(`/questions/${id}/answers?${params.toString()}`);
}

async function renderQuestion(id, targetAnswerId = null, options = {}) {
  if (!Number.isInteger(id) || id < 1) throw new Error('问题编号不正确');
  if (state.currentQuestion !== id) {
    state.currentQuestion = id;
    state.answerPage = 1;
  }

  const routeAtStart = location.hash;
  const questionPromise = options.question
    ? Promise.resolve(options.question)
    : api('/questions/' + id);
  const [question, initialPage, savedAnswers] = await Promise.all([
    questionPromise,
    answerPageForQuestion(id, targetAnswerId ? 1 : state.answerPage),
    getSavedAnswerIds(),
  ]);
  let answerList = initialPage;
  if (targetAnswerId) {
    while (!answerList.items.some((answer) => answer.id === targetAnswerId) && answerList.has_next) {
      if (location.hash !== routeAtStart) return;
      answerList = await answerPageForQuestion(id, answerList.page + 1);
    }
    if (!answerList.items.some((answer) => answer.id === targetAnswerId)) answerList = initialPage;
  } else if (!answerList.items.length && answerList.page > 1) {
    answerList = await answerPageForQuestion(id, Math.max(1, answerList.pages || 1));
  }

  let answers = answerList.items || [];
  if (answers.length) {
    const details = await Promise.all(answers.map((answer) => api('/answers/' + answer.id).catch(() => null)));
    answers = answers.map((answer, index) => ({
      ...answer,
      ...(details[index] || {}),
      content: (details[index] && details[index].content) || answer.content_preview || '',
    }));
  }

  if (location.hash !== routeAtStart) return;
  state.answerPage = answerList.page;
  const me = currentUser();
  const isOwner = Boolean(me && question.author && me.id === question.author.id);
  const isAdmin = Boolean(me && me.role === 'admin');
  const canManageQuestion = isOwner || isAdmin;
  const categoryName = question.category ? question.category.name : '未分类';
  const tags = (question.tags || [])
    .map((name) => `<span class="tag-chip">#${esc(name)}</span>`)
    .join('');

  $('#view').innerHTML = `
    <a class="back" href="#home">← 返回问题列表</a>
    <article class="detail-card">
      <div class="row">
        <span class="tag">${esc(categoryName)}</span>
        ${question.is_solved ? '<span class="tag resolved">已解决</span>' : ''}
      </div>
      <h2 style="margin-top:14px">${esc(question.title)}</h2>
      <div class="meta">
        ${esc(authorName(question.author))} · ${dateText(question.created_at)} ·
        ${question.views_count || 0} 浏览 · ${answerList.total || 0} 个回答
      </div>
      <div class="detail-body">${esc(question.content || '').replace(/\n/g, '<br>')}</div>
      ${tags ? `<div class="tag-list">${tags}</div>` : ''}
      <div class="actions">
        <button class="action ${question.is_favorited ? 'favorite-btn is-active' : ''}" aria-pressed="${Boolean(question.is_favorited)}" data-act="fav-q">${question.is_favorited ? '★ 已收藏' : '☆ 收藏'}</button>
        <button class="action" data-act="like-q">${question.is_liked ? '♥' : '♡'} ${question.likes_count || 0}</button>
        ${canManageQuestion ? `<button class="action" data-act="edit-q">编辑</button>
        <button class="action danger" data-act="delete-q">删除</button>` : ''}
        ${canManageQuestion ? `<button class="action" data-act="${question.is_solved ? 'unsolve-q' : 'solve-q'}">${question.is_solved ? '标记未解决' : '标记已解决'}</button>` : ''}
        ${canManageQuestion && question.accepted_answer_id ? '<button class="action" data-act="unaccept-q">取消采纳</button>' : ''}
      </div>
    </article>

    <div class="panel" style="margin-top:16px">
      <div class="row" style="justify-content:space-between;align-items:center">
        <h3>${answerList.total || 0} 个回答</h3>
        <label class="muted">排序
          <select id="answerSort">
            <option value="oldest" ${state.answerSort === 'oldest' ? 'selected' : ''}>最早</option>
            <option value="newest" ${state.answerSort === 'newest' ? 'selected' : ''}>最新</option>
            <option value="hottest" ${state.answerSort === 'hottest' ? 'selected' : ''}>最热</option>
          </select>
        </label>
      </div>
      <p class="muted">同学经验仅供参考。涉及学分、奖学金、毕业和办事流程时，请核对学校最新官方通知。</p>
      ${answers.length
        ? answers.map((answer) => answerHtml(answer, question, canManageQuestion, isAdmin, me, savedAnswers)).join('')
        : '<p class="muted">还没有回答，来写第一个回答吧。</p>'}
      ${answerList.total ? answerPager(answerList) : ''}
      <form id="replyForm" class="form-stack">
        <textarea class="reply-box" name="content" required minlength="2" maxlength="5000" placeholder="分享你的经验或建议…"></textarea>
          ${state.mode === 'demo' ? `<p class="muted">以下来源信息仅用于个人演示，保存在当前浏览器。</p><div class="source-fields">
          <label>来源名称（可选）<input name="source_name" maxlength="120"></label>
          <label>来源链接（可选）<input name="source_url" type="url" maxlength="500"></label>
          <label>适用范围（可选）<input name="applicable_scope" maxlength="120"></label>
          <label>信息日期（可选）<input name="information_updated_at" type="date"></label>
        </div>` : ''}
        <div class="actions"><button class="primary solid" type="submit">提交回答</button></div>
      </form>
    </div>`;

  $('#answerSort').onchange = (event) => {
    state.answerSort = event.target.value;
    state.answerPage = 1;
    renderQuestion(id, null, { question });
  };

  $$('[data-act]', $('#view')).forEach((button) => {
    button.onclick = () => {
      const action = button.dataset.act;
      const answerId = Number(button.dataset.id || 0);
      safe(async () => {
        if (!currentUser()) {
          requireLogin(() => renderQuestion(id));
          return;
        }
        if (action === 'comment-a') {
          const form = $(`[data-followup="${answerId}"]`, $('#view'));
          form.hidden = false;
          form.elements.content.focus();
          return;
        }
        if (action === 'fav-q') {
          await api(`/questions/${id}/favorite`, question.is_favorited ? 'DELETE' : 'PUT');
          notify(question.is_favorited ? '已取消收藏问题' : '问题已收藏');
        } else if (action === 'like-q') {
          await api(`/questions/${id}/like`, question.is_liked ? 'DELETE' : 'PUT');
        } else if (action === 'solve-q') {
          await api(`/questions/${id}/solve`, 'POST');
        } else if (action === 'unsolve-q') {
          await api(`/questions/${id}/solve`, 'DELETE');
        } else if (action === 'unaccept-q') {
          await api(`/questions/${id}/accept`, 'DELETE');
        } else if (action === 'accept-a') {
          await api(`/questions/${id}/accept`, 'POST', { answer_id: answerId });
        } else if (action === 'like-a') {
          const answer = answers.find((item) => item.id === answerId);
          await api(`/answers/${answerId}/like`, answer?.is_liked ? 'DELETE' : 'PUT');
          notify(answer?.is_liked ? '已取消点赞' : '已点赞');
        } else if (action === 'fav-a') {
          const wasSaved = savedAnswers.has(answerId);
          await api(`/answers/${answerId}/favorite`, wasSaved ? 'DELETE' : 'PUT');
          notify(wasSaved ? '已取消收藏回答' : '回答已收藏');
        } else if (action === 'edit-q') {
          if (!(await editQuestion(id))) return;
        } else if (action === 'delete-q') {
          if (!(await deleteQuestion(id))) return;
          location.hash = '#home';
          return;
        } else if (action === 'edit-a') {
          const answer = answers.find((item) => item.id === answerId);
          if (!answer || !(await editAnswer(answer))) return;
        } else if (action === 'delete-a') {
          const answer = answers.find((item) => item.id === answerId);
          if (!answer || !(await deleteAnswer(answer))) return;
        }
        await renderQuestion(id);
      });
    };
  });

  $$('[data-page]', $('#view')).forEach((button) => {
    if (button.disabled) return;
    button.onclick = () => {
      state.answerPage = Number(button.dataset.page);
      renderQuestion(id, null, { question });
    };
  });

  $$('[data-followup]', $('#view')).forEach((form) => {
    $('[data-cancel-followup]', form).onclick = () => { form.hidden = true; };
    form.onsubmit = (event) => {
      event.preventDefault();
      const content = form.elements.content.value.trim();
      safe(async () => {
        await api(`/answers/${form.dataset.followup}/comments`, 'POST', { content });
        await renderQuestion(id);
      });
    };
  });

  $('#replyForm').onsubmit = (event) => {
    event.preventDefault();
    if (!requireLogin(() => renderQuestion(id))) return;
    const form = new FormData(event.target);
    safe(async () => {
      const payload = { content: String(form.get('content') || '').trim() };
      if (state.mode === 'demo') {
        for (const field of ['source_name', 'source_url', 'applicable_scope', 'information_updated_at']) {
          payload[field] = String(form.get(field) || '').trim() || null;
        }
      }
      await api(`/questions/${id}/answers`, 'POST', payload);
      event.target.reset();
      await renderQuestion(id);
    });
  };

  if (targetAnswerId) {
    const target = document.getElementById(`answer-${targetAnswerId}`);
    if (target) {
      target.classList.add('answer-focus');
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: 'center' });
      setTimeout(() => target.classList.remove('answer-focus'), 1800);
    } else {
      notify('找不到这条回答，可能已被删除。');
    }
  }
}

function answerPager(page) {
  const pages = Math.max(1, page.pages || 1);
  const current = Math.min(Math.max(1, page.page || 1), pages);
  return `<div class="pagination">
    <button data-page="${current - 1}" ${current <= 1 ? 'disabled' : ''}>上一页</button>
    <span>第 ${current} / ${pages} 页 · 共 ${page.total || 0} 条回答</span>
    <button data-page="${current + 1}" ${current >= pages ? 'disabled' : ''}>下一页</button>
  </div>`;
}

/* 提问--------------------------------------------------------------- */

async function renderAsk() {
  if (!requireLogin(() => { location.hash = '#ask'; render(); })) return;
  await loadCategories();
  $('#view').innerHTML = `<div class="panel">
    <h2>提出你的问题</h2>
    <p class="muted">描述清楚背景，更容易得到有帮助的回答。</p>
    <form id="askForm" class="form-stack">
      <label>问题标题<input name="title" required minlength="4" maxlength="100" placeholder="用一句话概括你的问题"></label>
      <label>选择分类<select name="category_slug" required>${formCategoryOptions(state.category)}</select></label>
      <label>详细描述<textarea name="content" required minlength="5" maxlength="5000" placeholder="你已经尝试了什么？希望得到哪方面的帮助？"></textarea></label>
      <label>标签（可选）<input name="tags" placeholder="用逗号分隔，最多 5 个"></label>
      <button class="primary solid" type="submit">发布问题</button>
    </form>
  </div>`;

  $('#askForm').onsubmit = (event) => {
    event.preventDefault();
    const form = new FormData(event.target);
    safe(async () => {
      const categorySlug = String(form.get('category_slug') || '').trim();
      if (!categorySlug) throw new Error('请选择问题分类');
      const question = await api('/questions', 'POST', {
        title: String(form.get('title') || '').trim(),
        content: String(form.get('content') || '').trim(),
        category_slug: categorySlug,
        tags: parseTags(form.get('tags')),
      });
      state.category = '';
      notify('发布成功');
      location.hash = `#question/${question.id}`;
    });
  };
}

function parseTags(raw) {
  return String(raw || '')
    .split(/[,，]/)
    .map((item) => item.trim().replace(/^#/, ''))
    .filter(Boolean)
    .slice(0, 5);
}

/* 我的收藏--------------------------------------------------------------- */

function favoriteCard(item) {
  const questionLink = `#question/${item.question_id || item.target_id}`;
  if (item.target_type === 'answer') {
    return `<article class="saved-answer-card">
      <div class="saved-kind">🔖 收藏的回答</div>
      <div class="saved-question-context"><span>问题</span><a href="${questionLink}">${esc(item.title)}</a></div>
      <div class="saved-answer-label">回答</div>
      <p class="saved-answer-body">${esc(item.content_preview || '')}</p>
      <a class="detail-answer-link" href="${questionLink}/answer/${item.target_id}">查看详细回答 →</a>
    </article>`;
  }
  return `<article class="question-card">
    <div class="question-top">
      <a class="question-title" href="${questionLink}">${esc(item.title)}</a>
      <span class="tag">★ 收藏的问题</span>
    </div>
    <p>${esc(item.content_preview || '')}</p>
    <div class="meta">
      <span>${esc(item.author_nickname || item.author_username || '匿名')}</span><span>·</span>
      <span>收藏于 ${dateText(item.created_at)}</span>
    </div>
  </article>`;
}

async function renderSaved() {
  if (!requireLogin(() => { location.hash = '#saved'; render(); })) return;
  const params = new URLSearchParams({
    page: String(state.favoritePage),
    page_size: String(PAGE_SIZE),
    target_type: state.favoriteType,
  });
  const data = await api('/me/favorites?' + params.toString());
  const options = [['question', '收藏的问题'], ['answer', '收藏的回答'], ['all', '全部收藏']]
    .map(([value, label]) => `<option value="${value}" ${state.favoriteType === value ? 'selected' : ''}>${label}</option>`)
    .join('');

  $('#view').innerHTML = `<div class="panel">
      <h2>我的收藏</h2>
      <p class="muted">想回看的问题和回答都在这里。</p>
      <div class="search-row"><select id="favoriteType">${options}</select></div>
    </div>
    ${data.items && data.items.length
      ? data.items.map((item) => favoriteCard(item)).join('')
      : '<div class="empty">还没有收藏。去发现一些有用的问题吧。</div>'}
    ${pagerHtml(data)}`;

  $('#favoriteType').onchange = (event) => {
    state.favoriteType = event.target.value;
    state.favoritePage = 1;
    renderSaved();
  };
  bindPager($('#view'), (page) => {
    state.favoritePage = page;
    renderSaved();
  });
}

/* 我的主页--------------------------------------------------------------- */

async function renderMine() {
  if (!requireLogin(() => { location.hash = '#mine'; render(); })) return;
  const me = await api('/auth/me');
  state.me = me;
  localStorage.setItem('muc_qa_user', JSON.stringify(me));

  const params = new URLSearchParams({ page: String(state.minePage), page_size: String(PAGE_SIZE) });
  const showingAnswers = state.mineType === 'answers';
  const data = await api(`/users/${me.id}/${state.mineType}?${params}`);
  const name = me.nickname || me.username;
  const avatar = /^https?:\/\//i.test(me.avatar_url || '')
    ? `<img src="${esc(me.avatar_url)}" alt="" referrerpolicy="no-referrer">`
    : esc((state.mode === 'demo' && me.avatar_url) || Array.from(name)[0] || '问');

  $('#view').innerHTML = `<section class="profile-hero"><div class="profile-overlay">
      <div class="profile-avatar">${avatar}</div>
      <div><div class="profile-kicker">民大问答 · 个人空间</div><h2>${esc(name)}</h2>
      <p>${esc(me.bio || '在这里整理自己的提问、回答和收藏。')}</p></div>
      <div class="profile-tools">
        <button class="action" id="editProfile">编辑资料</button>
        <button class="action profile-logout" id="logout">退出登录</button>
      </div>
    </div></section>
    <div class="profile-stats">
      <button data-profile-tab="questions" aria-pressed="${!showingAnswers}"><strong>${me.questions_count || 0}</strong><span>我的提问</span></button>
      <button data-profile-tab="answers" aria-pressed="${showingAnswers}"><strong>${me.answers_count || 0}</strong><span>我的回答</span></button>
      <button data-profile-tab="saved"><strong>${me.favorites_count || 0}</strong><span>我的收藏</span></button>
    </div>
    ${data.items.length
      ? data.items.map((item) => showingAnswers ? answerResultCard(item) : questionCard(item, true)).join('')
      : `<div class="empty">${showingAnswers ? '你还没有回答。' : '你还没有提问。<a href="#ask">发布第一个问题 →</a>'}</div>`}
    ${pagerHtml(data)}`;

  $('#logout').onclick = logout;
  $('#editProfile').onclick = () => openProfileEditor(me);
  $$('[data-profile-tab]', $('#view')).forEach((button) => {
    button.onclick = () => {
      const tab = button.dataset.profileTab;
      if (tab === 'saved') {
        location.hash = '#saved';
        return;
      }
      state.mineType = tab;
      state.minePage = 1;
      safe(renderMine);
    };
  });
  bindPager($('#view'), (page) => {
    state.minePage = page;
    safe(renderMine);
  });

  $$('[data-edit-q]', $('#view')).forEach((button) => {
    button.onclick = () => safe(async () => {
      if (await editQuestion(Number(button.dataset.editQ))) await renderMine();
    });
  });
  $$('[data-delete-q]', $('#view')).forEach((button) => {
    button.onclick = () => safe(async () => {
      if (await deleteQuestion(Number(button.dataset.deleteQ))) await renderMine();
    });
  });
}

function openProfileEditor(me) {
  const editor = $('#profileEditor');
  const picker = $('#avatarPicker');
  const avatarInput = $('#profileAvatarInput');
  const avatars = $$('[data-avatar]', picker);
  const demo = state.mode === 'demo';
  let selectedAvatar = me.avatar_url || null;
  picker.hidden = !demo;
  $('#profileAvatarField').hidden = demo;
  $('#profileNameInput').value = me.nickname || '';
  $('#profileBioInput').value = me.bio || '';
  avatarInput.value = !demo ? me.avatar_url || '' : '';
  const markAvatar = () => avatars.forEach((button) => {
    const selected = button.dataset.avatar === selectedAvatar;
    button.classList.toggle('selected', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
  avatars.forEach((button) => {
    button.onclick = () => {
      selectedAvatar = button.dataset.avatar;
      markAvatar();
    };
  });
  markAvatar();
  $('#profileEditError').hidden = true;
  $('#cancelProfile').onclick = () => { editor.hidden = true; };
  $('#profileForm').onsubmit = (event) => {
    event.preventDefault();
    safe(async () => {
      const updated = await api('/auth/me', 'PATCH', {
        nickname: $('#profileNameInput').value.trim() || null,
        bio: $('#profileBioInput').value.trim() || null,
        avatar_url: demo ? selectedAvatar : avatarInput.value.trim() || null,
      });
      state.me = updated;
      localStorage.setItem('muc_qa_user', JSON.stringify(updated));
      editor.hidden = true;
      renderHeader();
      notify('个人资料已更新');
      if (location.hash === '#mine') await renderMine();
    }, '#profileEditError');
  };
  editor.hidden = false;
  $('#profileNameInput').focus();
}

/* 登录/注册--------------------------------------------------------------- */

function setAuthKind(kind) {
  authKind = kind;
  $('#loginTab').classList.toggle('active', kind === 'login');
  $('#registerTab').classList.toggle('active', kind === 'register');
  const demo = state.mode === 'demo';
  $('#emailField').hidden = demo || kind !== 'register';
  $('#emailField input').required = !demo && kind === 'register';
  $('#passwordField').hidden = demo;
  $('#passwordField input').required = !demo;
  const username = $('#authForm [name=username]');
  username.minLength = demo ? 1 : 3;
  if (demo) username.removeAttribute('pattern');
  else if (kind === 'register') username.pattern = '[A-Za-z0-9_]+';
  else username.removeAttribute('pattern');
  if ($('#authError')) {
    $('#authError').hidden = true;
    $('#authError').textContent = '';
  }
}

function openAuth(kind = 'login') {
  $('#modal').hidden = false;
  setAuthKind(kind);
  const demo = state.mode === 'demo';
  $('#authSwitch').hidden = demo;
  $('#authHint').textContent = demo
    ? '输入昵称即可体验。数据只保存在当前浏览器，请勿填写真实账号或密码。'
    : '登录后可以提问、回答和收藏。注册需要邮箱与至少 8 位、同时包含字母和数字的密码。';
  $('#authForm [name=username]').focus();
}

function closeAuth() {
  $('#modal').hidden = true;
  afterAuth = null;
  if ($('#authError')) {
    $('#authError').hidden = true;
    $('#authError').textContent = '';
  }
}

function logout() {
  clearSession();
  renderHeader();
  location.hash = '#home';
  render();
}

/* 路由---------------------------------------------------------------  */

function setActive(route) {
  $$('.desktop-nav a,.mobile-nav a').forEach((link) => {
    link.classList.toggle('active', link.getAttribute('href') === `#${route}`);
  });
}

async function render() {
  const route = location.hash.slice(1) || 'home';
  const page = route.split('/')[0];
  document.body.className = `page-${page}`;
  setActive(page);
  window.scrollTo({ top: 0, behavior: 'instant' });
  try {
    if (route.startsWith('question/')) {
      const [, questionId, section, answerId] = route.split('/');
      await renderQuestion(Number(questionId), section === 'answer' ? Number(answerId) : null);
    } else if (route === 'ask') {
      await renderAsk();
    } else if (route === 'saved') {
      await renderSaved();
    } else if (route === 'mine') {
      await renderMine();
    } else {
      await renderHome();
    }
  } catch (error) {
    $('#view').innerHTML = `<div class="empty">页面暂时无法加载：${esc(error.message || '未知错误')}。<a href="#home">返回首页</a></div>`;
    notify(error.message || '加载失败');
  }
}

/* --------------------------------------------------------------- 个人演示模式
 * 没有后端时，用 localStorage 模拟同一套接口：路径、方法、请求体、返回字段
 * 都尽量与 backend/app/api/v1 保持一致，方便同一套渲染代码复用。
 */

function demoDate(seed) {
  const day = 1 + (seed % 27);
  const hour = 8 + (seed % 10);
  const minute = (seed * 7) % 60;
  return new Date(Date.UTC(2026, 10, day, hour, minute, 0)).toISOString();
}

function buildDemoStore() {
  const categories = FALLBACK_CATEGORIES.map((category, index) => ({
    ...category,
    description: null,
    sort_order: (index + 1) * 10,
  }));
  const bySlug = Object.fromEntries(categories.map((category) => [category.slug, category]));
  const users = [{
    id: 1,
    username: 'demo_student',
    nickname: '演示同学',
    email: 'demo@example.invalid',
    bio: '演示账号，数据只保存在本机浏览器。',
    role: 'student',
    avatar_url: null,
    is_active: true,
    created_at: demoDate(1),
  }];
  const questions = [];
  let questionId = 0;
  for (const [topic, titles] of Object.entries(DEMO_TOPICS)) {
    const slug = DEMO_CATEGORY_SLUGS[topic] || 'others';
    const category = bySlug[slug];
    for (const title of titles) {
      questionId += 1;
      questions.push({
        id: questionId,
        author_id: 1,
        category_id: category.id,
        title: `${title}？`,
        content: '演示提问：想听听大家的经验和建议。具体办理方式、时间和地点请以学校最新官方通知为准。',
        tags: [topic],
        views_count: (questionId * 7) % 40,
        is_solved: false,
        accepted_answer_id: null,
        created_at: demoDate(questionId),
        updated_at: demoDate(questionId),
      });
    }
  }
  return {
    schema_version: 3,
    users,
    categories,
    questions,
    answers: [],
    favorites: [],
    question_likes: [],
    answer_likes: [],
    nextId: questionId + 1,
  };
}

function saveDemo(store) {
  localStorage.setItem('muc_qa_demo', JSON.stringify(store));
}

function demoStore() {
  let store = null;
  try {
    store = JSON.parse(localStorage.getItem('muc_qa_demo') || 'null');
  } catch {
    store = null;
  }
  const legacy = store && Array.isArray(store.questions) && Array.isArray(store.users) && !Array.isArray(store.categories);
  if (legacy) store = migrateLegacyDemo(store);
  const fresh = !store || store.schema_version !== 3;
  if (fresh) store = buildDemoStore();
  if (fresh || legacy || !store.reference_answers_version) {
    addDemoReferences(store);
    saveDemo(store);
  }
  return store;
}

function migrateLegacyDemo(old) {
  const store = buildDemoStore();
  const date = (value) => typeof value === 'string' && value ? value : demoDate(1);
  const categoryFor = (name) => store.categories.find((category) =>
    category.slug === (DEMO_CATEGORY_SLUGS[name] || 'others'));
  store.users = old.users.map((user) => ({
    ...user,
    nickname: user.nickname || user.username,
    avatar_url: user.avatar || null,
    role: 'student',
    created_at: date(user.created_at),
  }));
  store.questions = old.questions.map((question) => ({
    ...question,
    content: question.body || '',
    category_id: categoryFor(question.category).id,
    tags: question.category ? [question.category] : [],
    views_count: 0,
    is_solved: Boolean(question.is_resolved),
    created_at: date(question.created_at),
    updated_at: date(question.updated_at || question.created_at),
  }));
  store.answers = (old.answers || []).map((answer) => ({
    ...answer,
    content: answer.body || '',
    is_accepted: store.questions.some((question) => question.accepted_answer_id === answer.id),
    created_at: date(answer.created_at),
    updated_at: date(answer.updated_at || answer.created_at),
  }));
  store.nextId = [...store.users, ...store.questions, ...store.answers]
    .reduce((next, item) => Math.max(next, item.id + 1), old.nextId || 1);
  store.answer_likes = (old.likes || []).filter((like) => store.answers.some((answer) => answer.id === like.answer_id));
  for (const [type, favorites] of [['question', old.favorites], ['answer', old.answer_favorites]]) {
    const targets = type === 'question' ? store.questions : store.answers;
    for (const favorite of favorites || []) {
      const targetId = favorite[type + '_id'];
      if (!targets.some((target) => target.id === targetId)) continue;
      store.favorites.push({
        id: store.nextId++, user_id: favorite.user_id,
        target_type: type, target_id: targetId, created_at: date(favorite.created_at),
      });
    }
  }
  return store;
}

function addDemoReferences(store) {
  const categoryFor = (name) => store.categories.find((item) =>
    item.slug === (DEMO_CATEGORY_SLUGS[name] || 'others'));
  const date = '2026-11-28';
  for (const [topic, title] of EXTRA_DEMO_QUESTIONS) {
    if (store.questions.some((question) => question.title === title)) continue;
    store.questions.push({
      id: store.nextId++, author_id: store.users[0].id, category_id: categoryFor(topic).id,
      title, content: '这是一个演示问题，欢迎分享经验。请以学校最新通知为准。',
      tags: [topic], views_count: 0, is_solved: false, accepted_answer_id: null,
      created_at: date, updated_at: date,
    });
  }
  let author = store.users.find((user) => user.username === 'demo_reference' || user.username === '小林同学');
  if (!author) {
    author = { id: store.nextId++, username: 'demo_reference', nickname: '小林同学', role: 'student', created_at: date };
    store.users.push(author);
  }
  for (const [topic, titleOrContent, answerContent] of DEMO_REFERENCES) {
    const title = answerContent ? titleOrContent : DEMO_TOPICS[topic][0] + '？';
    const question = store.questions.find((item) => item.title === title);
    if (!question || store.answers.some((item) => item.question_id === question.id && item.source_name === '同学经验参考')) continue;
    store.answers.push({
      id: store.nextId++, question_id: question.id, author_id: author.id,
      content: answerContent || titleOrContent, source_name: '同学经验参考',
      applicable_scope: '经验分享，请核对最新通知', information_updated_at: date,
      is_reference: true, is_accepted: false, created_at: date, updated_at: date, comments: [],
    });
  }
  store.reference_answers_version = 1;
}

function demoUser(store, id) {
  return store.users.find((user) => user.id === Number(id)) || { id: 0, username: '匿名', nickname: '匿名' };
}

function demoCategory(store, id) {
  return store.categories.find((category) => category.id === Number(id)) || null;
}

function demoQuestion(store, id) {
  const question = store.questions.find((item) => item.id === Number(id));
  if (!question) throw new Error('问题不存在或已被删除');
  return question;
}

function demoAnswer(store, id) {
  const answer = store.answers.find((item) => item.id === Number(id));
  if (!answer) throw new Error('回答不存在或已被删除');
  return answer;
}

function demoAuthUser(store) {
  const cached = currentUser();
  if (!cached) throw new Error('请先登录后再操作');
  const user = store.users.find((item) => item.id === cached.id);
  if (!user) throw new Error('账号不存在或已被删除');
  return user;
}

function demoUserBrief(user) {
  return {
    id: user.id,
    username: user.username,
    nickname: user.nickname || user.username,
    avatar_url: user.avatar_url || null,
  };
}

function demoCategoryOut(store, category) {
  if (!category) return null;
  return {
    ...category,
    questions_count: store.questions.filter((question) => question.category_id === category.id).length,
  };
}

function demoQuestionBrief(store, question) {
  const category = demoCategory(store, question.category_id);
  return {
    id: question.id,
    title: question.title,
    content_preview: preview(question.content),
    author: demoUserBrief(demoUser(store, question.author_id)),
    category: demoCategoryOut(store, category),
    tags: question.tags || [],
    views_count: question.views_count || 0,
    answers_count: store.answers.filter((answer) => answer.question_id === question.id).length,
    likes_count: store.question_likes.filter((like) => like.question_id === question.id).length,
    favorites_count: store.favorites.filter((favorite) => favorite.target_type === 'question' && favorite.target_id === question.id).length,
    is_solved: Boolean(question.is_solved),
    accepted_answer_id: question.accepted_answer_id ?? null,
    created_at: question.created_at,
    updated_at: question.updated_at,
  };
}

function demoQuestionDetail(store, question, viewer) {
  return {
    ...demoQuestionBrief(store, question),
    content: question.content,
    is_liked: viewer ? store.question_likes.some((like) => like.question_id === question.id && like.user_id === viewer.id) : null,
    is_favorited: viewer ? store.favorites.some((favorite) => favorite.target_type === 'question' && favorite.target_id === question.id && favorite.user_id === viewer.id) : null,
  };
}

function demoAnswerBrief(store, answer) {
  return {
    id: answer.id,
    question_id: answer.question_id,
    content_preview: preview(answer.content),
    author: demoUserBrief(demoUser(store, answer.author_id)),
    likes_count: store.answer_likes.filter((like) => like.answer_id === answer.id).length,
    is_accepted: Boolean(answer.is_accepted),
    created_at: answer.created_at,
    updated_at: answer.updated_at,
  };
}

function demoAnswerDetail(store, answer, viewer) {
  return {
    ...demoAnswerBrief(store, answer),
    content: answer.content,
    source_name: answer.source_name,
    source_url: answer.source_url,
    applicable_scope: answer.applicable_scope,
    information_updated_at: answer.information_updated_at,
    is_reference: answer.is_reference,
    comments: answer.comments || [],
    is_liked: viewer ? store.answer_likes.some((like) => like.answer_id === answer.id && like.user_id === viewer.id) : null,
  };
}

function demoMe(store, user) {
  return {
    id: user.id,
    username: user.username,
    nickname: user.nickname || user.username,
    avatar_url: user.avatar_url || null,
    bio: user.bio || null,
    role: user.role || 'student',
    created_at: user.created_at,
    email: user.email || `${user.username}@demo.invalid`,
    is_active: true,
    questions_count: store.questions.filter((question) => question.author_id === user.id).length,
    answers_count: store.answers.filter((answer) => answer.author_id === user.id).length,
    favorites_count: store.favorites.filter((favorite) => favorite.user_id === user.id).length,
  };
}

function demoPage(items, page, size) {
  const total = items.length;
  const pages = Math.ceil(total / size);
  return {
    items: items.slice((page - 1) * size, page * size),
    total,
    page,
    page_size: size,
    pages,
    has_prev: page > 1,
    has_next: page * size < total,
  };
}

function demoSortQuestions(store, list, sort) {
  const answers = (id) => store.answers.filter((answer) => answer.question_id === id).length;
  const likes = (id) => store.question_likes.filter((like) => like.question_id === id).length;
  const favorites = (id) => store.favorites.filter((favorite) => favorite.target_type === 'question' && favorite.target_id === id).length;
  const newest = (a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id;
  switch (sort) {
    case 'oldest':
      list.sort((a, b) => a.created_at.localeCompare(b.created_at) || a.id - b.id);
      break;
    case 'updated':
      list.sort((a, b) => b.updated_at.localeCompare(a.updated_at) || b.id - a.id);
      break;
    case 'most_answers':
      list.sort((a, b) => answers(b.id) - answers(a.id) || newest(a, b));
      break;
    case 'most_views':
      list.sort((a, b) => (b.views_count || 0) - (a.views_count || 0) || b.id - a.id);
      break;
    case 'most_likes':
      list.sort((a, b) => likes(b.id) - likes(a.id) || b.id - a.id);
      break;
    case 'hottest':
      list.sort((a, b) => {
        const score = (question) => likes(question.id) * 5 + answers(question.id) * 3 + favorites(question.id) * 2;
        return score(b) - score(a) || (b.views_count || 0) - (a.views_count || 0) || b.id - a.id;
      });
      break;
    default:
      list.sort(newest);
  }
  return list;
}

function demoSetFavorite(store, user, targetType, targetId, active) {
  const index = store.favorites.findIndex((favorite) =>
    favorite.user_id === user.id && favorite.target_type === targetType && favorite.target_id === targetId);
  if (active && index < 0) {
    store.favorites.push({
      id: store.nextId++,
      user_id: user.id,
      target_type: targetType,
      target_id: targetId,
      created_at: new Date().toISOString(),
    });
  }
  if (!active && index >= 0) store.favorites.splice(index, 1);
  saveDemo(store);
  return store.favorites.filter((favorite) => favorite.target_type === targetType && favorite.target_id === targetId).length;
}

function demoSetLike(store, collection, key, targetId, userId, active) {
  const items = store[collection];
  const index = items.findIndex((item) => item[key] === targetId && item.user_id === userId);
  if (active && index < 0) items.push({ [key]: targetId, user_id: userId });
  if (!active && index >= 0) items.splice(index, 1);
  saveDemo(store);
}

function demoApi(path, method = 'GET', body) {
  const store = demoStore();
  const url = new URL(path, 'http://demo.local');
  const pathname = url.pathname;
  const params = url.searchParams;
  const page = Math.max(1, Number(params.get('page') || 1));
  const size = Math.min(100, Math.max(1, Number(params.get('page_size') || PAGE_SIZE)));
  const viewer = currentUser();

  if (pathname === '/health' && method === 'GET') {
    return { status: 'ok', database: { backend: 'demo', location: 'localStorage', ok: true } };
  }

  if (pathname === '/categories' && method === 'GET') {
    return store.categories.map((category) => demoCategoryOut(store, category));
  }

  if (pathname === '/auth/register' && method === 'POST') {
    const username = String(body?.username || '').trim();
    if (username.length < 3 || username.length > 20) throw new Error('用户名需为 3-20 位');
    if (store.users.some((user) => user.username.toLowerCase() === username.toLowerCase())) {
      throw new Error('该用户名已被注册');
    }
    const user = {
      id: store.nextId++,
      username,
      nickname: username,
      email: String(body?.email || '').trim() || `${username}@demo.invalid`,
      bio: null,
      role: 'student',
      avatar_url: null,
      is_active: true,
      created_at: new Date().toISOString(),
    };
    store.users.push(user);
    saveDemo(store);
    return { access_token: 'demo-token', token_type: 'Bearer', expires_in: 604800, user: demoMe(store, user) };
  }

  if (pathname === '/auth/login' && method === 'POST') {
    const username = String(body?.username || '').trim();
    if (!username) throw new Error('请输入昵称');
    let user = store.users.find((item) => item.username.toLowerCase() === username.toLowerCase());
    if (!user) {
      user = {
        id: store.nextId++,
        username,
        nickname: username,
        email: `${username}@demo.invalid`,
        bio: null,
        role: 'student',
        avatar_url: null,
        is_active: true,
        created_at: new Date().toISOString(),
      };
      store.users.push(user);
      saveDemo(store);
    }
    return { access_token: 'demo-token', token_type: 'Bearer', expires_in: 604800, user: demoMe(store, user) };
  }

  if (pathname === '/auth/me' && ['GET', 'PATCH'].includes(method)) {
    const user = demoAuthUser(store);
    if (method === 'PATCH') {
      for (const key of ['nickname', 'bio', 'avatar_url']) {
        if (key in body) user[key] = body[key];
      }
      saveDemo(store);
    }
    return demoMe(store, user);
  }

  if (pathname === '/questions' && method === 'GET') {
    let list = store.questions.slice();
    const keyword = String(params.get('q') || '').trim().toLowerCase();
    if (keyword) {
      list = list.filter((question) => `${question.title} ${question.content}`.toLowerCase().includes(keyword));
    }
    const categorySlug = params.get('category');
    if (categorySlug) {
      const category = store.categories.find((item) => item.slug.toLowerCase() === categorySlug.toLowerCase());
      if (!category) throw new Error('指定的分类不存在');
      list = list.filter((question) => question.category_id === category.id);
    }
    const tag = params.get('tag');
    if (tag) {
      list = list.filter((question) =>
        (question.tags || []).some((name) => name.toLowerCase() === tag.toLowerCase()));
    }
    const authorId = params.get('author_id');
    if (authorId) list = list.filter((question) => question.author_id === Number(authorId));
    const solved = params.get('is_solved');
    if (solved === 'true' || solved === 'false') {
      list = list.filter((question) => Boolean(question.is_solved) === (solved === 'true'));
    }
    if (params.get('only_unanswered') === 'true') {
      list = list.filter((question) => store.answers.every((answer) => answer.question_id !== question.id));
    }
    demoSortQuestions(store, list, params.get('sort') || 'newest');
    return demoPage(list.map((question) => demoQuestionBrief(store, question)), page, size);
  }

  if (pathname === '/questions' && method === 'POST') {
    const user = demoAuthUser(store);
    const title = String(body?.title || '').trim();
    const content = String(body?.content || '').trim();
    if (title.length < 4 || title.length > 100) throw new Error('标题需为 4-100 个字符');
    if (content.length < 5 || content.length > 5000) throw new Error('正文需为 5-5000 个字符');
    let categoryId = null;
    if (body?.category_slug) {
      const category = store.categories.find((item) => item.slug === body.category_slug);
      if (!category) throw new Error('指定的分类不存在');
      categoryId = category.id;
    }
    const now = new Date().toISOString();
    const question = {
      id: store.nextId++,
      author_id: user.id,
      category_id: categoryId,
      title,
      content,
      tags: Array.isArray(body?.tags) ? body.tags.slice(0, 5) : [],
      views_count: 0,
      is_solved: false,
      accepted_answer_id: null,
      created_at: now,
      updated_at: now,
    };
    store.questions.push(question);
    saveDemo(store);
    return demoQuestionDetail(store, question, user);
  }

  let match = pathname.match(/^\/questions\/(\d+)$/);
  if (match) {
    const question = demoQuestion(store, match[1]);
    if (method === 'GET') {
      question.views_count = (question.views_count || 0) + 1;
      saveDemo(store);
      return demoQuestionDetail(store, question, viewer);
    }
    const user = demoAuthUser(store);
    if (user.id !== question.author_id && user.role !== 'admin') throw new Error('只能修改自己的内容');
    if (method === 'PATCH') {
      if (body?.title !== undefined) {
        const title = String(body.title).trim();
        if (title.length < 4 || title.length > 100) throw new Error('标题需为 4-100 个字符');
        question.title = title;
      }
      if (body?.content !== undefined) {
        const content = String(body.content).trim();
        if (content.length < 5 || content.length > 5000) throw new Error('正文需为 5-5000 个字符');
        question.content = content;
      }
      if (body?.category_slug !== undefined) {
        const category = store.categories.find((item) => item.slug === body.category_slug);
        question.category_id = category ? category.id : null;
      }
      if (body?.tags !== undefined) question.tags = Array.isArray(body.tags) ? body.tags.slice(0, 5) : [];
      question.updated_at = new Date().toISOString();
      saveDemo(store);
      return demoQuestionDetail(store, question, user);
    }
    if (method === 'DELETE') {
      const answerIds = store.answers.filter((answer) => answer.question_id === question.id).map((answer) => answer.id);
      store.questions = store.questions.filter((item) => item.id !== question.id);
      store.answers = store.answers.filter((answer) => answer.question_id !== question.id);
      store.question_likes = store.question_likes.filter((like) => like.question_id !== question.id);
      store.favorites = store.favorites.filter((favorite) =>
        !(favorite.target_type === 'question' && favorite.target_id === question.id) &&
        !(favorite.target_type === 'answer' && answerIds.includes(favorite.target_id)));
      store.answer_likes = store.answer_likes.filter((like) => !answerIds.includes(like.answer_id));
      saveDemo(store);
      return null;
    }
    throw new Error(`不支持的请求：${method} ${pathname}`);
  }

  match = pathname.match(/^\/questions\/(\d+)\/answers$/);
  if (match) {
    const question = demoQuestion(store, match[1]);
    if (method === 'GET') {
      const sort = (params.get('sort') || 'oldest').toLowerCase();
      if (!['oldest', 'newest', 'hottest'].includes(sort)) {
        throw new Error('不支持的排序方式');
      }
      const likeCount = (answerId) => store.answer_likes.filter((like) => like.answer_id === answerId).length;
      const items = store.answers
        .filter((answer) => answer.question_id === question.id)
        .sort((a, b) => {
          if (sort === 'newest') return b.created_at.localeCompare(a.created_at) || b.id - a.id;
          if (sort === 'hottest') {
            return (Number(b.is_accepted) - Number(a.is_accepted))
              || (likeCount(b.id) - likeCount(a.id))
              || a.created_at.localeCompare(b.created_at)
              || a.id - b.id;
          }
          return a.created_at.localeCompare(b.created_at) || a.id - b.id;
        });
      const pageData = demoPage(items.map((answer) => demoAnswerBrief(store, answer)), page, size);
      return {
        question_id: question.id,
        question_title: question.title,
        items: pageData.items,
        total: pageData.total,
        page: pageData.page,
        page_size: pageData.page_size,
        pages: pageData.pages,
        has_prev: pageData.has_prev,
        has_next: pageData.has_next,
        accepted_answer_id: question.accepted_answer_id ?? null,
      };
    }
    if (method === 'POST') {
      const user = demoAuthUser(store);
      const content = String(body?.content || '').trim();
      if (content.length < 2 || content.length > 5000) throw new Error('回答需为 2-5000 个字符');
      const now = new Date().toISOString();
      const answer = {
        id: store.nextId++,
        question_id: question.id,
        author_id: user.id,
        content,
        is_accepted: false,
        source_name: body?.source_name || null,
        source_url: body?.source_url || null,
        applicable_scope: body?.applicable_scope || null,
        information_updated_at: body?.information_updated_at || null,
        created_at: now,
        updated_at: now,
      };
      store.answers.push(answer);
      saveDemo(store);
      return demoAnswerDetail(store, answer, user);
    }
    throw new Error(`不支持的请求：${method} ${pathname}`);
  }

  match = pathname.match(/^\/questions\/(\d+)\/solve$/);
  if (match) {
    const question = demoQuestion(store, match[1]);
    const user = demoAuthUser(store);
    if (user.id !== question.author_id && user.role !== 'admin') throw new Error('只能修改自己的内容');
    question.is_solved = method === 'POST';
    question.updated_at = new Date().toISOString();
    saveDemo(store);
    return demoQuestionDetail(store, question, user);
  }

  match = pathname.match(/^\/questions\/(\d+)\/accept$/);
  if (match) {
    const question = demoQuestion(store, match[1]);
    const user = demoAuthUser(store);
    if (user.id !== question.author_id && user.role !== 'admin') throw new Error('只能修改自己的内容');
    if (method === 'POST') {
      const answer = demoAnswer(store, body?.answer_id);
      if (answer.question_id !== question.id) throw new Error('该回答不属于当前问题');
      store.answers
        .filter((item) => item.question_id === question.id)
        .forEach((item) => { item.is_accepted = item.id === answer.id; });
      question.accepted_answer_id = answer.id;
      question.is_solved = true;
    } else if (method === 'DELETE') {
      store.answers
        .filter((item) => item.question_id === question.id)
        .forEach((item) => { item.is_accepted = false; });
      question.accepted_answer_id = null;
      question.is_solved = false;
    } else {
      throw new Error(`不支持的请求：${method} ${pathname}`);
    }
    question.updated_at = new Date().toISOString();
    saveDemo(store);
    return demoQuestionDetail(store, question, user);
  }

  match = pathname.match(/^\/questions\/(\d+)\/(like|favorite)$/);
  if (match) {
    const question = demoQuestion(store, match[1]);
    const user = demoAuthUser(store);
    const active = method === 'PUT';
    if (!['PUT', 'DELETE'].includes(method)) throw new Error(`不支持的请求：${method} ${pathname}`);
    if (match[2] === 'like') {
      demoSetLike(store, 'question_likes', 'question_id', question.id, user.id, active);
      return {
        liked: active,
        likes_count: store.question_likes.filter((like) => like.question_id === question.id).length,
      };
    }
    const count = demoSetFavorite(store, user, 'question', question.id, active);
    return { favorited: active, favorites_count: count };
  }

  match = pathname.match(/^\/answers\/(\d+)\/comments$/);
  if (match && method === 'POST') {
    const answer = demoAnswer(store, match[1]);
    const user = demoAuthUser(store);
    const content = String(body?.content || '').trim();
    if (!content || content.length > 1000) throw new Error('留言需为 1–1000 个字符');
    const comment = { id: store.nextId++, author: user.nickname || user.username, body: content };
    (answer.comments ||= []).push(comment);
    saveDemo(store);
    return comment;
  }

  match = pathname.match(/^\/answers\/(\d+)$/);
  if (match) {
    const answer = demoAnswer(store, match[1]);
    if (method === 'GET') {
      return demoAnswerDetail(store, answer, viewer);
    }
    const user = demoAuthUser(store);
    if (user.id !== answer.author_id && user.role !== 'admin') throw new Error('只能修改自己的内容');
    if (method === 'PATCH') {
      const content = String(body?.content || '').trim();
      if (content.length < 2 || content.length > 5000) throw new Error('回答需为 2-5000 个字符');
      answer.content = content;
      answer.updated_at = new Date().toISOString();
      saveDemo(store);
      return demoAnswerDetail(store, answer, user);
    }
    if (method === 'DELETE') {
      const question = store.questions.find((item) => item.id === answer.question_id);
      store.answers = store.answers.filter((item) => item.id !== answer.id);
      store.answer_likes = store.answer_likes.filter((like) => like.answer_id !== answer.id);
      store.favorites = store.favorites.filter((favorite) =>
        !(favorite.target_type === 'answer' && favorite.target_id === answer.id));
      if (question && question.accepted_answer_id === answer.id) {
        question.accepted_answer_id = null;
      }
      saveDemo(store);
      return null;
    }
    throw new Error(`不支持的请求：${method} ${pathname}`);
  }

  match = pathname.match(/^\/answers\/(\d+)\/(like|favorite)$/);
  if (match) {
    const answer = demoAnswer(store, match[1]);
    const user = demoAuthUser(store);
    const active = method === 'PUT';
    if (!['PUT', 'DELETE'].includes(method)) throw new Error(`不支持的请求：${method} ${pathname}`);
    if (match[2] === 'like') {
      demoSetLike(store, 'answer_likes', 'answer_id', answer.id, user.id, active);
      return {
        liked: active,
        likes_count: store.answer_likes.filter((like) => like.answer_id === answer.id).length,
      };
    }
    const count = demoSetFavorite(store, user, 'answer', answer.id, active);
    return { favorited: active, favorites_count: count };
  }

  if (pathname === '/me/favorites' && method === 'GET') {
    const user = demoAuthUser(store);
    const targetType = params.get('target_type');
    let list = store.favorites.filter((favorite) => favorite.user_id === user.id);
    if (targetType && targetType !== 'all') {
      list = list.filter((favorite) => favorite.target_type === targetType);
    }
    list.sort((a, b) => b.created_at.localeCompare(a.created_at));
    const items = list.map((favorite) => {
      if (favorite.target_type === 'question') {
        const question = demoQuestion(store, favorite.target_id);
        const author = demoUser(store, question.author_id);
        return {
          favorite_id: favorite.id,
          target_type: 'question',
          target_id: question.id,
          title: question.title,
          content_preview: preview(question.content),
          question_id: question.id,
          author_username: author.username,
          author_nickname: author.nickname || author.username,
          created_at: favorite.created_at,
        };
      }
      const answer = demoAnswer(store, favorite.target_id);
      const question = demoQuestion(store, answer.question_id);
      const author = demoUser(store, answer.author_id);
      return {
        favorite_id: favorite.id,
        target_type: 'answer',
        target_id: answer.id,
        title: question.title,
        content_preview: preview(answer.content),
        question_id: answer.question_id,
        author_username: author.username,
        author_nickname: author.nickname || author.username,
        created_at: favorite.created_at,
      };
    });
    return demoPage(items, page, size);
  }

  match = pathname.match(/^\/users\/(\d+)\/questions$/);
  if (match) {
    const userId = Number(match[1]);
    if (!store.users.some((user) => user.id === userId)) throw new Error('用户不存在');
    const list = demoSortQuestions(
      store,
      store.questions.filter((question) => question.author_id === userId),
      params.get('sort') || 'newest',
    );
    return demoPage(list.map((question) => demoQuestionBrief(store, question)), page, size);
  }

  match = pathname.match(/^\/users\/(\d+)\/answers$/);
  if (match && method === 'GET') {
    const userId = Number(match[1]);
    if (!store.users.some((user) => user.id === userId)) throw new Error('用户不存在');
    const answers = store.answers.filter((answer) => answer.author_id === userId)
      .sort((left, right) => right.id - left.id);
    return demoPage(answers.map((answer) => demoAnswerBrief(store, answer)), page, size);
  }

  match = pathname.match(/^\/users\/(\d+)$/);
  if (match) {
    const user = store.users.find((item) => item.id === Number(match[1]));
    if (!user) throw new Error('用户不存在');
    const questionsCount = store.questions.filter((question) => question.author_id === user.id).length;
    const answersCount = store.answers.filter((answer) => answer.author_id === user.id).length;
    return {
      id: user.id,
      username: user.username,
      nickname: user.nickname || user.username,
      avatar_url: user.avatar_url || null,
      bio: user.bio || null,
      role: user.role || 'student',
      created_at: user.created_at,
      questions_count: questionsCount,
      answers_count: answersCount,
      likes_received: 0,
      favorites_count: store.favorites.filter((favorite) => favorite.user_id === user.id).length,
    };
  }

  if (pathname === '/search' && method === 'GET') {
    const keyword = String(params.get('q') || '').trim();
    if (!keyword) throw new Error('关键词不能为空');
    const needle = keyword.toLowerCase();
    const type = (params.get('type') || 'all').toLowerCase();
    if (!['all', 'question', 'answer'].includes(type)) throw new Error('不支持的搜索范围');
    const questionItems = store.questions
      .filter((question) => `${question.title} ${question.content}`.toLowerCase().includes(needle))
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);
    const answerItems = store.answers
      .filter((answer) => answer.content.toLowerCase().includes(needle))
      .sort((a, b) => b.created_at.localeCompare(a.created_at) || b.id - a.id);
    const questionsPage = type === 'answer'
      ? demoPage([], page, size)
      : demoPage(questionItems.map((question) => demoQuestionBrief(store, question)), page, size);
    const answersPage = type === 'question'
      ? demoPage([], page, size)
      : demoPage(answerItems.map((answer) => demoAnswerBrief(store, answer)), page, size);
    return { query: keyword, questions: questionsPage, answers: answersPage };
  }

  throw new Error(`未知操作：${method} ${pathname}`);
}

function showGuideIfNeeded() {
    const guide = $('#guide');
    if (!guide) return;
    const steps = [
        { icon: '🌿', title: '先从“发现”开始', text: '搜索课程、选课、宿舍和校园生活问题，先看看有没有同学分享过经验。', demo: '<strong>发现：</strong>输入“选课”或“图书馆”，再点“搜索”。' },
        { icon: '✍️', title: '找不到就自己问', text: '点击“提问”，写清楚背景、年级或校区，问题越具体，越容易得到有用回答。', demo: '<strong>提问：</strong>标题 + 分类 + 详细描述，发布后会进入问题详情。', route: '#ask' },
        { icon: '💬', title: '回答与互动', text: '可以回答问题，也能点赞或收藏有帮助的回答。个人演示模式还可留言追问。', demo: '<strong>详情页：</strong>查看回答、点赞、收藏或采纳。' },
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

/* 启动---------------------------------------------------------------  */

$('#authButton').onclick = () => {
  if (currentUser()) logout();
  else openAuth();
};
$$('[data-close]').forEach((button) => { button.onclick = closeAuth; });
$('#loginTab').onclick = () => setAuthKind('login');
$('#registerTab').onclick = () => setAuthKind('register');

$('#authForm').onsubmit = (event) => {
  event.preventDefault();
  const form = new FormData(event.target);
  const username = String(form.get('username') || '').trim();
  const password = String(form.get('password') || '');
  const email = String(form.get('email') || '').trim();

  safe(async () => {
    let result;
    if (state.mode === 'live' && authKind === 'register') {
      result = await api('/auth/register', 'POST', { username, email, password });
    } else {
      result = await api('/auth/login', 'POST', { username, password });
    }
    setSession(result);
    $('#modal').hidden = true;
    renderHeader();
    const next = afterAuth;
    afterAuth = null;
    if (next) next();
    else render();
  }, '#authError');
};

window.addEventListener('hashchange', render);

(async () => {
  const useHealthCheck = ['localhost', '127.0.0.1'].includes(location.hostname) || location.protocol === 'file:' || location.port === '5500';
  let incompatibleBackend = false;
  if (useHealthCheck) {
    try {
      const options = typeof AbortSignal !== 'undefined' && AbortSignal.timeout
        ? { signal: AbortSignal.timeout(1500) }
        : {};
      const response = await fetch(API + '/health', options);
      const health = response.ok ? await response.json() : null;
      const compatible = health?.status === 'ok' && health?.database?.ok === true;
      incompatibleBackend = response.ok && !compatible;
      state.mode = compatible ? 'live' : 'demo';
    } catch {
      state.mode = 'demo';
    }
  } else {
    state.mode = 'demo';
  }

  if (state.mode === 'demo') {
    if (token() === 'demo' && currentUser()) {
      localStorage.setItem('muc_qa_token', 'demo-token');
    } else if (token() !== 'demo-token') {
      clearSession();
    }
    notify(incompatibleBackend
      ? '端口上的服务与当前前端不匹配，已进入个人演示模式。连接后端请在 backend 目录运行 python run.py。'
      : '当前为个人演示模式：数据只保存在你的浏览器中，其他同学看不到。');
  } else {
    if (['demo', 'demo-token'].includes(token())) clearSession();
    if (token()) {
      try {
        const me = await api('/auth/me');
        localStorage.setItem('muc_qa_user', JSON.stringify(me));
        state.me = me;
      } catch {
        clearSession();
      }
    }
  }

  await loadCategories();
  renderCategoryNav();
  renderHeader();
  if (!location.hash.startsWith('#question/')) showGuideIfNeeded();
  render();
})();
