import type { IconName } from './Icon'

export type GuideRole = 'teacher' | 'student'
export type GuideCategory = 'quickstart' | 'workflow' | 'advanced' | 'review' | 'account'

export interface GuideLink {
  label: string
  to: string
  icon?: IconName
}

export type GuideBlock =
  | { type: 'text'; text: string }
  | { type: 'steps'; title?: string; items: string[] }
  | { type: 'list'; title?: string; items: string[] }
  | { type: 'note'; title: string; text: string; tone?: 'info' | 'warning' }
  | { type: 'links'; links: GuideLink[] }

export interface GuideSection {
  id: string
  role: GuideRole | 'all'
  category: GuideCategory
  title: string
  summary: string
  keywords: string[]
  blocks: GuideBlock[]
}

export interface OnboardingSlide {
  id: 'welcome' | 'capabilities' | 'quickstart' | 'safety'
  eyebrow: string
  title: string
  description: string
  features?: { icon: IconName; title: string; text: string }[]
  steps?: { title: string; text: string }[]
  notices?: { title: string; text: string }[]
}

export interface TourStep {
  id: string
  path: string
  title: string
  description: string
  selectors: string[]
  guideAnchor: string
}

export interface ChecklistItem {
  id: string
  title: string
  description: string
  sectionId: string
}

export interface FaqItem {
  id: string
  role: GuideRole | 'all'
  question: string
  answer: string
  details?: string[]
  keywords: string[]
}

export const ONBOARDING_SLIDES: Record<GuideRole, OnboardingSlide[]> = {
  teacher: [
    {
      id: 'welcome',
      eyebrow: '家长 / 管理员入门',
      title: '把时间花在真正的错题上',
      description: 'AI错题训练围绕错题本展开：拍照或手动添加错题，AI 自动归纳知识点并生成讲解；每天按知识点到期和错题数量自动强化，考前还能做综合突击。',
      features: [
        { icon: 'pen', title: '添加错题', text: '拍照或手动录入，支持可交互图形填空；原图不保存。' },
        { icon: 'target', title: 'AI 归纳知识点', text: '按数学思想归类，同类题统一整理。' },
        { icon: 'sparkles', title: '讲解与举一反三', text: '每题都有 AI 讲解和同知识点应用题。' },
      ],
    },
    {
      id: 'capabilities',
      eyebrow: '核心能力',
      title: '今日强化 + 错题复习 + 综合突击',
      description: '不用再录整张试卷，错题本身就是训练单位。',
      features: [
        { icon: 'sparkles', title: '今日强化', text: '每天 10 道题：5 道选择题、3 道填空题、2 道图形填空题，按知识点到期和错题数量自动组卷。' },
        { icon: 'bookmark', title: '错题本', text: '浏览、重做、查看讲解和配图，支持举一反三换一批。' },
        { icon: 'target', title: '综合突击', text: '考前每个待复习知识点出 1 题，只当模拟测试。' },
        { icon: 'book', title: '素材库', text: '管理员或家长在「账号设置」粘贴同一背景的例题，AI 提取背景卡；今日强化和举一反三会按权重随机使用。' },
      ],
    },
    {
      id: 'quickstart',
      eyebrow: '三步快速开始',
      title: '先跑通一道错题的闭环',
      description: '第一次只需要录入一道错题，就能看到知识点归纳、讲解和今日强化。',
      steps: [
        { title: '创建孩子档案', text: '在「孩子档案」填写孩子姓名，可按需开通学生登录账号。' },
        { title: '添加错题', text: '在首页或错题复习页点「添加错题」，拍照或手动填写；图形填空题可填写图形描述和各空答案，生成可交互图形。' },
        { title: '开始今日强化', text: '首页点「今日强化」，系统自动生成 10 道题（5 道选择题、3 道填空题、2 道图形填空题）；提交后错题会自动进入错题本。' },
      ],
    },
    {
      id: 'safety',
      eyebrow: '开始之前',
      title: 'AI 辅助学习，家长保留最终判断',
      description: 'AI 识别、知识点归纳、出题和讲解都可能出错，需要家长抽查。',
      notices: [
        { title: '照片只用于本次识别', text: '添加错题的照片在识别确认后不会保存；题目配图以文字描述和 SVG 保存。' },
        { title: '错题数据很重要', text: '管理员可删除错题或标记已掌握；家长可以编辑，学生可以添加但不能修改已有错题。' },
        { title: '保护隐私', text: '拍照或填写时尽量去掉与学习无关的姓名、电话、住址等个人信息。' },
      ],
    },
  ],
  student: [
    {
      id: 'welcome',
      eyebrow: '学生入门',
      title: '错题就是你的专属练习册',
      description: '你可以把自己做错的题加进来，也可以每天完成今日强化、查看讲解和练习综合突击。',
      features: [
        { icon: 'plus', title: '随时添加错题', text: '拍照或手动录入做错的题，AI 会自动整理知识点。' },
        { icon: 'sparkles', title: '今日强化', text: '每天 10 道题（5 选择、3 填空、2 图形填空），做完提交立即看到得分和解析。' },
        { icon: 'target', title: '综合突击', text: '考前模拟，覆盖所有待复习知识点。' },
      ],
    },
    {
      id: 'capabilities',
      eyebrow: '怎么用最有效',
      title: '先做强化，再回错题本订正',
      description: '今日强化做错的题会自动进入错题本，错题复习可以重做、看讲解和再练一题。',
      features: [
        { icon: 'bookmark', title: '错题本', text: '每个知识点下的错题集中查看，支持显示答案和重新作答。' },
        { icon: 'lightbulb', title: 'AI 讲解', text: '看答案解析、易错点和记忆技巧，还可以问这道题。' },
        { icon: 'book', title: '举一反三', text: '每道错题可以换一批新的同知识点应用题。' },
      ],
    },
    {
      id: 'quickstart',
      eyebrow: '三步开始',
      title: '完成今天的练习',
      description: '在首页就能开始。',
      steps: [
        { title: '进入今日强化', text: '点击首页「今日强化」，等待 AI 生成 10 道题（5 道选择题、3 道填空题、2 道图形填空题）。' },
        { title: '作答并提交', text: '提交前可以修改选项；全部答完后点击提交，只能提交一次。' },
        { title: '查看结果和错题', text: '提交后查看得分、解析；错题会自动进入错题本，之后可以继续复习。' },
      ],
    },
    {
      id: 'safety',
      eyebrow: '学习提醒',
      title: '认真独立完成，解析仅作参考',
      description: 'AI 出题和解析偶尔会有误，遇到疑问可以点「问这道题」或请家长一起看。',
      notices: [
        { title: '提交后不能重做今日强化', text: '同一套今日强化只能提交一次，第二天会自动生成新的一套。' },
        { title: '综合突击必须完成', text: '开始综合突击后需要完成并提交，不能中途放弃或重开。' },
        { title: '账号安全', text: '不要把自己的密码告诉别人；忘记密码请找家长重置。' },
      ],
    },
  ],
}

export const TOUR_STEPS: Record<GuideRole, TourStep[]> = {
  teacher: [
    {
      id: 'tour-home', path: '/', title: '首页：今日强化与添加错题',
      description: '首页并列两个主入口：今日强化和添加错题；下方是待复习错题、知识点和到期概览。',
      selectors: ['[data-tour="main-nav"]'], guideAnchor: 'teacher-quickstart',
    },
    {
      id: 'tour-mistakes', path: '/mistakes', title: '错题复习',
      description: '按知识点浏览错题，支持搜索、编辑、重新作答、查看讲解、举一反三和问这道题。',
      selectors: ['[data-tour="mistake-list"]'], guideAnchor: 'teacher-mistakes',
    },
    {
      id: 'tour-settings', path: '/settings', title: '账号、知识点词典与素材库',
      description: '管理员和家长可以在「账号设置」维护应用题素材库（粘贴同一背景例题 → AI 提取背景卡 → 核对入库）；管理员还可以维护知识点词典、家长账号和邀请码。',
      selectors: ['[data-tour="settings"]'], guideAnchor: 'teacher-settings',
    },
  ],
  student: [
    {
      id: 'tour-home', path: '/', title: '首页：今日强化与添加错题',
      description: '每天从这里开始今日强化，也可以随时添加自己的错题。',
      selectors: ['[data-tour="main-nav"]'], guideAnchor: 'student-quickstart',
    },
    {
      id: 'tour-mistakes', path: '/mistakes', title: '错题复习',
      description: '查看错题、显示答案、重新作答、看讲解和问这道题。',
      selectors: ['[data-tour="mistake-list"]'], guideAnchor: 'student-mistakes',
    },
    {
      id: 'tour-settings', path: '/settings', title: '账号设置',
      description: '查看当前账号、修改密码或退出登录。',
      selectors: ['[data-tour="settings"]'], guideAnchor: 'student-account',
    },
  ],
}

export const GUIDE_SECTIONS: GuideSection[] = [
  {
    id: 'teacher-quickstart', role: 'teacher', category: 'quickstart',
    title: '家长快速开始：完成第一道错题的闭环',
    summary: '创建孩子档案、添加错题、做一次今日强化。',
    keywords: ['家长', '新手', '快速', '开始', '错题', '强化'],
    blocks: [
      { type: 'text', text: '现在整个项目以错题训练为主体，不再需要录入整张试卷。一次只处理一道错题，流程更轻。' },
      { type: 'steps', title: '推荐顺序', items: [
        '在「孩子档案」创建孩子姓名；需要孩子自己登录使用时，再开通学生账号。',
        '在首页或「错题复习」点「添加错题」，拍照识别或手动填写。也可以同时填写配图描述并生成预览图。',
        '保存后 AI 会自动归纳标准知识点、生成讲解和「举一反三」。到首页点「今日强化」开始每天 10 道题（5 道选择题、3 道填空题、2 道图形填空题）。',
        '孩子提交后查看得分和错题，做错的题会自动进入错题本，知识点到期时间也会按本次结果更新。',
      ] },
      { type: 'links', links: [
        { label: '孩子档案', to: '/students', icon: 'users' },
        { label: '错题复习', to: '/mistakes', icon: 'bookmark' },
        { label: '今日强化', to: '/daily', icon: 'sparkles' },
      ] },
    ],
  },
  {
    id: 'teacher-mistakes', role: 'teacher', category: 'workflow',
    title: '错题录入、知识点归纳与讲解',
    summary: '拍照识别、手动编辑、知识点词典和复习记录。',
    keywords: ['错题', '添加', '拍照', '识别', '知识点', '讲解', '举一反三', '配图'],
    blocks: [
      { type: 'text', text: '添加错题时可以拍照识别，也可以直接手动填写。照片只用于本次识别，确认保存后不会保留原图。' },
      { type: 'list', title: '知识点如何归纳', items: [
        '保存错题时，后端会强制调用 AI 根据题干和正确答案归纳知识点，按数学思想/题型归类，而不是按表面字眼。',
        '例如所有排队问题，不管是间隔还是从前往后数位置，都会归到同一个「排队问题」。',
        'AI 优先复用已有知识点词典，确实没有合适的才自动新增；人工只有管理员可以新增、编辑、合并、删除知识点。',
        '同一知识点新增错题会立即到期并清零连续掌握次数。',
        '管理员把错题改到其他知识点后，AI 会自动按新知识点重新生成讲解；管理员和家长也可以手动点「重新生成讲解」。',
      ] },
      { type: 'list', title: '编辑与权限', items: [
        '管理员：拥有全部权限，包括删除错题、标记/恢复已掌握、管理知识点词典和素材库。',
        '家长：可以新增错题、编辑已有错题、维护应用题素材库，不能删除错题、不能标记已掌握，也不能修改知识点词典。',
        '学生：可以新增错题、参加复习和训练，不能编辑或删除已有错题，也不能维护素材库。',
      ] },
      { type: 'note', title: '配图与图形填空', text: '低年级题目有图时，拍照识别会提取配图描述；录入时可预览或重新生成 SVG 配图。图形填空题在「可交互图形填空」中填写图形描述和各空答案（每行一个），生成带空位的可交互图形；错题复习时直接在图中填写并自动检查。', tone: 'info' },
      { type: 'links', links: [{ label: '去错题复习', to: '/mistakes', icon: 'bookmark' }] },
    ],
  },
  {
    id: 'teacher-daily', role: 'teacher', category: 'workflow',
    title: '今日强化与综合突击规则',
    summary: '选题权重、到期规则、提交判卷和错题入库。',
    keywords: ['今日强化', '综合突击', '到期', '权重', '错题', '选择题', '素材库', '举一反三'],
    blocks: [
      { type: 'text', text: '今日强化每天一套 10 道题，固定题型配比：5 道单项选择题、3 道填空题、2 道图形填空题，由系统自动选题，不需要用户选择知识点、题量或难度。当天未提交可以继续作答；提交后不能重做，次日重新生成。' },
      { type: 'list', title: '今日强化选题规则', items: [
        '只统计状态为待复习的错题（包括手动录入和今日强化做错的题），已掌握的不计入。',
        '权重 = 待复习错题数 ×（已到期 ? 2 : 1）；到期优先，错题数量相差不到一半时到期知识点一定排在前面。',
        '选择前 5 个知识点各出 2 道题；不足 5 个知识点时，把 10 道题尽量均匀分配。',
        '应用题优先使用素材库背景，纯算术和图形题保持素题面；需要配图的题目自动生成 SVG。',
        '填空题直接在题干横线处填写；图形填空题直接在图中空格填写；两类填空题都逐空判分并显示正确答案。',
        '提交后按每个知识点的 2 道题结果更新到期：全对连续掌握 +1，按 1/3/7/16/30 天排下次；有错则连续掌握归零，1 天后到期。',
        '做错的题自动进入错题本；与已有待复习错题标准化题干相同时合并，避免重复卡片。',
      ] },
      { type: 'list', title: '综合突击', items: [
        '考前模拟：覆盖所有有待复习错题的知识点，每个知识点 1 道选择题。',
        '每次开始生成一套新题；同一时间只允许一套未提交试卷，不能放弃重开。',
        '只判卷展示结果，不写入错题库、不更新知识点到期、不计入统计、不保留历史列表。',
      ] },
      { type: 'links', links: [{ label: '今日强化', to: '/daily', icon: 'sparkles' }, { label: '综合突击', to: '/comprehensive', icon: 'target' }] },
    ],
  },
  {
    id: 'teacher-settings', role: 'teacher', category: 'advanced',
    title: '管理员与家长：知识点词典与应用题素材库',
    summary: '管理员维护知识点词典；管理员和家长都可以维护素材库背景卡，让 AI 出题更贴合孩子。',
    keywords: ['管理员', '家长', '知识点', '词典', '合并', '素材库', '应用题', '背景', '设置', '例题', '题材', '品类'],
    blocks: [
      { type: 'text', text: '在「账号设置」中，管理员可以维护知识点词典、家庭成员账号和邀请码；管理员和家长都可以维护应用题素材库。素材库用于给今日强化和错题讲解的「举一反三」提供生活化背景。' },
      { type: 'list', title: '知识点词典', items: [
        '标准名称、别名、数学思想/判别标准；AI 归纳时优先复用。',
        '合并知识点时错题迁到目标知识点，源知识点删除；任意一方到期则合并后立即到期，连续掌握次数清零。',
        '仍有错题引用的知识点不能直接删除，需要先合并或改挂错题。',
      ] },
      { type: 'steps', title: '应用题素材库怎么用', items: [
        '以管理员或家长账号进入「账号设置 → 应用题素材库」，一次粘贴围绕同一背景（同一部动画、游戏、运动或生活场景）的若干道例题，可以带答案；一次提交只对应一张背景卡。',
        '点击「AI 提取背景卡」，AI 会归纳题材、品类、人物、地点、活动/事件和可用道具元素；如果提示疑似混有多个背景，建议拆开分别入库。',
        '核对并修改提取出的词条和原始例题，点击「确认入库」。入库后可在列表中编辑或删除；删除素材不会影响已经生成的讲解。',
        '之后生成今日强化题和「举一反三」时会自动抽取背景卡，不需要在题目里手动选择素材。',
      ] },
      { type: 'list', title: '素材库生效规则', items: [
        '今日强化出题和错题讲解的「举一反三」会按现有权重随机抽取背景卡；素材越新权重越高，旧素材随时间衰减但保留基础权重。',
        '同一套今日强化会尽量不重复使用同一张背景卡；举一反三每次生成或换一批时重新抽取。',
        '今日强化中纯算术题和图形题保持素题面；没有素材或 AI 判断背景不适合该知识点时，会退回普通题面。',
        '管理员和家长可以新增、编辑、删除素材；知识点词典仍只有管理员可以维护，学生只能使用生成结果。',
      ] },
      { type: 'note', title: '什么样的素材更好用', text: '每个背景准备 3～5 道同题材例题即可；人物、地点、活动和道具写得越具体，生成的应用题越贴合孩子的兴趣。', tone: 'info' },
      { type: 'links', links: [{ label: '打开账号设置', to: '/settings', icon: 'settings' }] },
    ],
  },
  {
    id: 'review-plan', role: 'all', category: 'review',
    title: '错题复习与艾宾浩斯到期',
    summary: '单题手动作答只记录熟练度，知识点到期负责训练节奏。',
    keywords: ['复习', '到期', '艾宾浩斯', '掌握', '1', '3', '7', '16', '30', '错题'],
    blocks: [
      { type: 'text', text: '错题本里的题只有「待复习」和「已掌握」两种状态。单题不再单独排期，到期时间挂在知识点上，避免错题一多就出现大量提醒。' },
      { type: 'list', title: '规则', items: [
        '今日强化选中的知识点，提交后按该知识点全部题目是否全对更新连续掌握次数和下次到期时间。',
        '全对：连续掌握 +1，依次按 1 / 3 / 7 / 16 / 30 天排下次到期；有错：归零，1 天后到期。',
        '手动新增错题、管理员把错题改挂到其他知识点，都会让目标知识点立即到期并清零连续掌握。',
        '错题复习页的「重新作答」只记录单题复习次数、连对和作答历史，不影响知识点到期。',
        '管理员可以隐蔽地标记已掌握或恢复待复习；家长和学生不能使用这两个操作。',
      ] },
      { type: 'note', title: '没有「今日到期」筛选了', text: '到期是知识点层面的调度信号，今日强化会自动按权重选择；错题复习页按知识点浏览即可。', tone: 'info' },
    ],
  },
  {
    id: 'account-security', role: 'all', category: 'account',
    title: '账号、密码与隐私',
    summary: '修改密码、找回密码和 AI 数据使用边界。',
    keywords: ['账号', '密码', '重置', '隐私', 'AI', '数据', '邀请码'],
    blocks: [
      { type: 'text', text: '所有家长和管理员共享同一个家庭工作区，学生账号只能看到自己孩子档案下的错题和训练记录。' },
      { type: 'list', title: '密码与权限', items: [
        '忘记密码：学生找家长重置，家长找管理员重置。',
        '在「账号设置 → 修改密码」可以自行修改密码，修改后其他设备会退出登录。',
        '只有管理员可以删除错题、标记已掌握、维护知识点词典；管理员和家长可以维护应用题素材库。',
      ] },
      { type: 'list', title: '隐私', items: [
        '添加错题的照片只用于识别，确认保存后不保留原图；题目配图以文字描述和 SVG 保存。',
        '错题内容会发送给系统配置的 AI 服务用于识别、归纳、讲解和出题。',
        '拍照时尽量裁去姓名、电话、住址等无关个人信息。',
      ] },
      { type: 'links', links: [{ label: '打开账号设置', to: '/settings', icon: 'settings' }] },
    ],
  },
  {
    id: 'student-quickstart', role: 'student', category: 'quickstart',
    title: '学生快速开始',
    summary: '登录、添加错题、做今日强化。',
    keywords: ['学生', '开始', '登录', '今日强化', '添加错题'],
    blocks: [
      { type: 'text', text: '你的错题和训练记录会绑定到自己的学生账号，别人不能修改你的已有错题。' },
      { type: 'steps', items: [
        '登录后进入首页，点击「今日强化」。',
        '等待 AI 生成 10 道题（5 道选择题、3 道填空题、2 道图形填空题），完成所有空格后提交判卷。',
        '提交后查看得分和解析；做错的题会进入错题本，之后可继续复习。',
      ] },
      { type: 'links', links: [{ label: '今日强化', to: '/daily', icon: 'sparkles' }, { label: '错题复习', to: '/mistakes', icon: 'bookmark' }] },
    ],
  },
  {
    id: 'student-mistakes', role: 'student', category: 'workflow',
    title: '错题复习与举一反三',
    summary: '查看错题、重新作答、显示答案、问这道题。',
    keywords: ['错题', '复习', '举一反三', '问这道题', '答案', '图形填空'],
    blocks: [
      { type: 'text', text: '在「错题复习」中你可以新增错题，但不能编辑或删除已有错题；发现题目有误可以请家长修改。' },
      { type: 'list', items: [
        '点「重新作答」写下答案并记录这次答对或答错。',
        '「显示答案」查看标准答案；「AI 讲解」查看解析。',
        '「举一反三」可以查看同知识点应用题，不够可以点「换一批」；学生端只显示新题题干。',
        '点「问这道题」可以针对当前错题向 AI 提问。',
        '图形填空题可以直接在图的空格里填写答案，点「检查答案」自动判分。',
        '今日强化的填空题在横线上直接填写，图形填空题在图中空格填写，提交后都能看到每个空的对错。',
      ] },
    ],
  },
  {
    id: 'student-account', role: 'student', category: 'account',
    title: '学生账号与安全',
    summary: '修改密码、忘记密码和隐私。',
    keywords: ['学生', '账号', '密码', '隐私'],
    blocks: [
      { type: 'text', text: '忘记密码请找家长重置；可以在「账号设置」修改自己的密码。' },
      { type: 'list', items: ['不要把自己的密码告诉别人。', '添加错题拍照时尽量不要拍到姓名、电话等个人信息。', '综合突击开始后必须完成并提交，不能中途放弃。'] },
    ],
  },
  {
    id: 'privacy-ai', role: 'all', category: 'account',
    title: 'AI 使用边界',
    summary: '了解 AI 可能出错的地方。',
    keywords: ['隐私', 'AI', '安全', '数据'],
    blocks: [
      { type: 'text', text: '知识点归纳、选择题生成、讲解和答疑都由 AI 辅助完成，偶尔会出错；重要内容请家长复核。' },
      { type: 'note', title: '需要家长确认的场景', text: '知识点分类、题目答案是否唯一、配图是否与题意一致、已掌握标记等，都建议家长抽查。', tone: 'warning' },
    ],
  },
]

export const LEARNING_CHECKLIST: Record<GuideRole, ChecklistItem[]> = {
  teacher: [
    { id: 'teacher-check-student', title: '创建孩子档案', description: '按需开通学生登录账号。', sectionId: 'teacher-quickstart' },
    { id: 'teacher-check-mistake', title: '添加并检查一道错题', description: '确认 AI 归纳的知识点符合题意。', sectionId: 'teacher-mistakes' },
    { id: 'teacher-check-daily', title: '完成一次今日强化', description: '理解到期和错题数量如何影响选题。', sectionId: 'teacher-daily' },
    { id: 'teacher-check-review', title: '了解错题复习与到期', description: '知道手动复习和知识点到期的区别。', sectionId: 'review-plan' },
    { id: 'teacher-check-materials', title: '添加一份应用题素材', description: '在「账号设置 → 应用题素材库」粘贴同一背景例题，提取并核对入库。', sectionId: 'teacher-settings' },
    { id: 'teacher-check-security', title: '检查账号与隐私', description: '知道如何重置密码并了解隐私边界。', sectionId: 'account-security' },
  ],
  student: [
    { id: 'student-check-login', title: '用自己的账号登录', description: '看到自己的错题和今日强化。', sectionId: 'student-quickstart' },
    { id: 'student-check-mistake', title: '学会添加错题', description: '可以拍照或手动填写。', sectionId: 'student-mistakes' },
    { id: 'student-check-daily', title: '完成一次今日强化并看解析', description: '提交前检查所有题都已作答。', sectionId: 'teacher-daily' },
    { id: 'student-check-security', title: '知道密码与隐私怎么处理', description: '忘记密码找家长。', sectionId: 'student-account' },
  ],
}

export const FAQ_ITEMS: FaqItem[] = [
  {
    id: 'faq-formats-limits', role: 'all',
    question: '添加错题支持哪些照片？会保存原图吗？',
    answer: '支持 JPG、PNG、WebP、HEIC 等常见图片。照片只用于本次识别，确认保存错题后不会保留原图；题目配图以文字描述和 SVG 保存。',
    details: ['字迹模糊时建议重新拍清晰一些，或直接手动填写。'],
    keywords: ['格式', '照片', '图片', '原图', '保存'],
  },
  {
    id: 'faq-knowledge', role: 'all',
    question: '为什么两道排队题现在是同一个知识点？AI 会乱归类吗？',
    answer: '知识点按题目本质对应的数学思想/题型归纳，而不是按表面字眼区分，所以排队间隔、排队位置都会归到「排队问题」。AI 优先复用已有词典，只有管理员能手动新增、编辑、合并或删除知识点。',
    details: ['如果发现分类不准，请管理员在「账号设置 → 知识点词典」中合并或修改，或直接在编辑错题时调整。'],
    keywords: ['知识点', '排队', '归纳', '词典', '合并'],
  },
  {
    id: 'faq-review-schedule', role: 'all',
    question: '知识点到期和复习间隔怎么算？',
    answer: '到期是知识点状态。今日强化包含该知识点并提交后：2 题全对则连续掌握 +1，按 1 / 3 / 7 / 16 / 30 天排下次到期；有错则连续掌握归零，1 天后到期。',
    details: ['手动新增错题或改挂知识点会让目标知识点立即到期。', '错题复习页的单题手动作答不影响知识点到期。'],
    keywords: ['复习', '到期', '间隔', '掌握', '1', '3', '7', '16', '30'],
  },
  {
    id: 'faq-daily-rules', role: 'all',
    question: '今日强化可以重做或换一套吗？',
    answer: '今日强化每天生成一套，提交前可以修改选项，提交后不能重做，第二天会自动生成新的一套。管理员有一个隐藏入口可以重新生成当天一套。',
    details: ['当天离开后再回来，可以继续作答或查看当天结果。'],
    keywords: ['今日强化', '重做', '换一套', '重新生成', '提交'],
  },
  {
    id: 'faq-comprehensive', role: 'all',
    question: '综合突击做错的题为什么不进错题本？',
    answer: '综合突击定位是考前模拟测试，只判卷展示结果，不写入错题库、不更新知识点到期，也不计入统计。考完后请家长把真实考试错题手动录入。',
    details: ['同一时间只能有一套未提交的综合突击试卷，不能放弃重开，必须提交后才能开始新一套。'],
    keywords: ['综合突击', '模拟', '错题本', '统计', '提交'],
  },
  {
    id: 'faq-materials', role: 'all',
    question: '应用题素材库是做什么的？必须配置吗？',
    answer: '素材库用于让今日强化和「举一反三」抽取孩子熟悉的背景（动画、游戏、运动、生活等）来包装应用题。它不是必填项：没有素材时会生成普通应用题，纯算术和图形题保持素题面。',
    details: ['素材由管理员或家长在「账号设置 → 应用题素材库」中粘贴同一背景的例题，AI 提取背景卡并核对入库。', '素材越新权重越高，旧素材会随时间衰减；删除素材不影响已有讲解。'],
    keywords: ['素材', '素材库', '背景', '应用题', '今日强化', '举一反三'],
  },
  {
    id: 'faq-diagram-fill', role: 'all',
    question: '图形中填空的题怎么录入、作答和判分？',
    answer: '录入错题时，在「可交互图形填空」填写图形描述和各空答案（每行一个），点「生成可交互图形」后保存。错题复习时直接在图中空格填写，点「检查答案」即可自动判分；今日强化中的图形填空题提交后逐空判分并显示正确答案，做错会自动进入错题本。',
    details: ['图形填空的答案会随空格保存在错题中，显示答案时可以看到每个空的正确答案。', '图形描述和空格答案修改后需要重新生成可交互图形再保存。', '题目配图与可交互图形复用同一张 SVG；空位较多时画布会自动加宽或在手机上支持横向滚动。'],
    keywords: ['图形', '图形填空', '填空', '可交互', '检查答案'],
  },
  {
    id: 'faq-mastered', role: 'all',
    question: '谁可以删除错题或标记已掌握？',
    answer: '只有管理员可以删除错题、标记已掌握或恢复待复习。家长可以新增和编辑已有错题，也可以维护应用题素材库；学生可以新增错题，但不能编辑、删除或标记掌握。',
    details: ['已掌握的错题不参与今日强化和综合突击选题。', '非管理员不能对已掌握错题重新作答。'],
    keywords: ['删除', '掌握', '权限', '管理员', '家长', '学生'],
  },
  {
    id: 'faq-examples-failed', role: 'all',
    question: '讲解一直生成中或失败了怎么办？',
    answer: '讲解生成是异步的，稍等页面会自动刷新；失败后可以点「重新生成」。错题详情里的「举一反三」也可以点「换一批」重新生成。',
    details: ['AI 讲解可能出错，请核对题意。'],
    keywords: ['讲解失败', '生成中', 'AI', '重新生成', '举一反三'],
  },
  {
    id: 'faq-export-scope', role: 'all',
    question: 'CSV 导出包含哪些错题？',
    answer: '导出对应当前复习状态和关键词筛选结果。需要完整导出时先清空筛选。',
    details: ['表格软件中文乱码时用 UTF-8 导入。'],
    keywords: ['CSV', '导出', '筛选', '乱码'],
  },
  {
    id: 'faq-session-expired', role: 'all',
    question: '提示会话过期或退回登录页怎么办？',
    answer: '重新登录即可。密码修改或被管理员重置后，旧设备会话会失效。',
    details: ['重新登录后检查刚才的修改或训练是否已经保存，再决定是否重试。'],
    keywords: ['会话', '401', '过期', '重新登录', '改密'],
  },
  {
    id: 'faq-forgot-password', role: 'all',
    question: '忘记密码分别找谁？',
    answer: '学生找家长重置；家长找管理员重置。',
    details: ['管理员可在「账号设置 → 账号与密码恢复」中重置其他账号密码。'],
    keywords: ['忘记密码', '学生', '家长', '管理员', '重置'],
  },
  {
    id: 'faq-weak-network', role: 'all',
    question: '生成题目或提交时网络不好怎么办？',
    answer: '生成题目时页面会自动刷新状态，请勿重复点击开始。提交前草稿答案会自动保存；提交时如果中断，重新进入页面确认是否已提交，不要重复提交。',
    details: ['如果持续失败，请检查网络后重试。'],
    keywords: ['弱网', '断网', '超时', '重试', '卡住'],
  },
  {
    id: 'faq-privacy', role: 'all',
    question: '照片和错题数据只在本地处理吗？',
    answer: '不是。错题内容会发送给系统配置的 AI 服务用于识别、归纳、讲解和出题；照片识别后不保留原图。',
    details: ['添加错题时尽量裁去与学习无关的姓名、联系方式等信息。'],
    keywords: ['隐私', 'AI', '照片', '数据'],
  },
]
