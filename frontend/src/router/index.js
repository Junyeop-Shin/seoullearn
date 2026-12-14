// 화면 주소 목록과 들어가기 전 검사(로그인, 관리자). 화면은 주소마다 따로 불러온다 (처음 여는 화면만 내려받게).
import { createRouter, createWebHistory } from 'vue-router'
import { auth, loadUser } from '../stores/auth'

const routes = [
  { path: '/login', component: () => import('../views/LoginView.vue'), meta: { public: true } },
  { path: '/privacy', component: () => import('../views/PrivacyView.vue'), meta: { public: true } },   // 개인정보 처리방침 (로그인 전에도 본다)
  { path: '/', component: () => import('../views/ChatView.vue') },
  // 멘티별 작업 공간: 문서는 모두 멘티 아래에서 쓴다
  { path: '/mentees', component: () => import('../views/MenteesView.vue') },
  { path: '/mentees/new', component: () => import('../views/RegisterView.vue') },
  { path: '/mentees/:alias', component: () => import('../views/MenteeView.vue') },
  { path: '/mentees/:alias/manage', component: () => import('../views/ManageView.vue') },
  { path: '/mentees/:alias/report/:no?', component: () => import('../views/ReportView.vue') },
  { path: '/mentees/:alias/completion', component: () => import('../views/CompletionView.vue') },
  { path: '/mentees/:alias/handover', component: () => import('../views/HandoverView.vue') },
  // 멘티와 무관한 도구
  { path: '/schedule', component: () => import('../views/ScheduleView.vue') },
  { path: '/ieumdan', component: () => import('../views/ContactsView.vue') },   // 이음단 연락처 (자치구별 카카오톡 채널)
  { path: '/places', component: () => import('../views/PlacesView.vue') },
  { path: '/allowance', component: () => import('../views/AllowanceView.vue') },
  { path: '/bonding', component: () => import('../views/BondingView.vue') },       // 친화·성장활동 기록과 증빙사진
  { path: '/extension', component: () => import('../views/ExtensionView.vue') },   // 시간확대 신청 요건 확인
  { path: '/admin/unanswered', component: () => import('../views/AdminUnansweredView.vue'), meta: { admin: true } },
  { path: '/vault', component: () => import('../views/VaultView.vue') },
  { path: '/settings', component: () => import('../views/SettingsView.vue') },
  // 예전 주소(양식별 화면)는 멘티 목록으로 보낸다
  { path: '/pre-contact', redirect: '/mentees' },
  { path: '/mentees/:alias/plan', redirect: (to) => `/mentees/${encodeURIComponent(to.params.alias)}` },
  { path: '/report', redirect: '/mentees' },
  { path: '/plan', redirect: '/mentees' },
  { path: '/completion', redirect: '/mentees' },
  { path: '/handover', redirect: '/mentees' },
  { path: '/:rest(.*)*', redirect: '/' },
]

export const router = createRouter({ history: createWebHistory(), routes })

// 새 판을 배포한 뒤 열려 있던 탭은 옛 화면 조각을 찾다 실패한다: 그 주소를 통째로 다시 불러온다
router.onError((e, to) => {
  if (/dynamically imported module|module script failed|Importing a module script/i.test(e?.message || '')) window.location.assign(to.fullPath)
})

// 처음 한 번만 서버 세션을 물어 로그인 여부를 정한다. meta.public이 없는 주소는 모두 로그인이 필요하다
router.beforeEach(async (to) => {
  if (!auth.checked) await loadUser()
  if (!to.meta.public && !auth.user) return '/login'
  if (to.path === '/login' && auth.user && !to.query.reset) return '/mentees'   // 재설정 주소는 로그인한 채로도 연다
  if (to.meta.admin && auth.user?.role !== 'ADMIN') return '/'
  return true
})
