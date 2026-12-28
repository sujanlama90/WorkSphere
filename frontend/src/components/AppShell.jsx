import { useEffect, useMemo, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import {
  Activity,
  Bell,
  BriefcaseBusiness,
  CheckSquare,
  CreditCard,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Clock3,
  FileArchive,
  FileBarChart,
  FileText,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  LockKeyhole,
  Menu,
  ShieldCheck,
  Ticket,
  Users,
  X,
} from 'lucide-react'
import api from '../api/axios'

const groups = [
  {
    label: 'Overview',
    items: [
      { label: 'Dashboard', path: '/dashboard', icon: LayoutDashboard, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
    ],
  },
  {
    label: 'My work',
    items: [
      { label: 'Projects', path: '/workspace/projects', icon: FolderKanban, roles: ['ADMIN', 'EMPLOYEE', 'CLIENT'] },
      { label: 'My projects', path: '/manager/my-projects', icon: FolderKanban, roles: ['PROJECT_MANAGER'] },
      { label: 'Tasks', path: '/workspace/tasks', icon: CheckSquare, roles: ['ADMIN', 'PROJECT_MANAGER'] },
      { label: 'My tasks', path: '/employee/my-tasks', icon: CheckSquare, roles: ['EMPLOYEE'] },
      { label: 'Project tasks', path: '/client/my-tasks', icon: CheckSquare, roles: ['CLIENT'] },
      { label: 'Project requests', path: '/workspace/requests', icon: FileText, roles: ['ADMIN', 'CLIENT'] },
      { label: 'Support tickets', path: '/workspace/tickets', icon: Ticket, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
      { label: 'Deliverables', path: '/workspace/deliverables', icon: FileArchive, roles: ['ADMIN', 'PROJECT_MANAGER', 'CLIENT'] },
      { label: 'Payments', path: '/workspace/payments', icon: CreditCard, roles: ['ADMIN', 'PROJECT_MANAGER', 'CLIENT'] },
    ],
  },
  {
    label: 'People & access',
    items: [
      { label: 'Clients', path: '/workspace/clients', icon: Users, roles: ['ADMIN', 'PROJECT_MANAGER'] },
      { label: 'Company access', path: '/workspace/join-requests', icon: ShieldCheck, roles: ['ADMIN', 'CLIENT'] },
      { label: 'User management', path: '/admin/users', icon: Users, roles: ['ADMIN'] },
      { label: 'Archived projects', path: '/workspace/archived-projects', icon: FileArchive, roles: ['ADMIN'] },
    ],
  },
  {
    label: 'Insights',
    items: [
      { label: 'Time tracking', path: '/workspace/time', icon: Clock3, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE'] },
      { label: 'Reports', path: '/workspace/reports', icon: FileBarChart, roles: ['ADMIN', 'PROJECT_MANAGER'] },
      { label: 'Activity log', path: '/workspace/activity', icon: Activity, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
      { label: 'Notifications', path: '/workspace/notifications', icon: Bell, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
    ],
  },
  {
    label: 'Account',
    items: [
      { label: 'Change password', path: '/change-password', icon: LockKeyhole, roles: ['ADMIN', 'PROJECT_MANAGER', 'EMPLOYEE', 'CLIENT'] },
    ],
  },
]

const pageTitles = {
  '/dashboard': 'Dashboard',
  '/profile': 'My profile',
  '/change-password': 'Account security',
  '/employee/my-tasks': 'My tasks',
  '/client/my-tasks': 'Project tasks',
  '/manager/my-projects': 'My projects',
  '/admin/users': 'User management',
  '/workspace/payments': 'Payments',
  '/workspace/deliverables': 'Deliverables',
}

const getTitle = (pathname) => {
  if (pageTitles[pathname]) return pageTitles[pathname]
  if (pathname.startsWith('/tasks/')) return 'Task details'
  if (pathname.startsWith('/workspace/')) {
    const key = pathname.split('/')[2]
    return {
      clients: 'Clients',
      'join-requests': 'Company access',
      projects: 'Projects',
      'archived-projects': 'Archived projects',
      requests: 'Project requests',
      tasks: 'Tasks',
      tickets: 'Support tickets',
      notifications: 'Notifications',
      time: 'Time tracking',
      reports: 'Reports',
      activity: 'Activity log',
    }[key] || 'Workspace'
  }
  return 'Workspace'
}

const initials = (user) => {
  const name = [user?.first_name, user?.last_name].filter(Boolean).join(' ') || user?.username || 'User'
  return name.split(/\\s+/).slice(0, 2).map((part) => part[0]?.toUpperCase()).join('')
}

function AppShell() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(true)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [collapsed, setCollapsed] = useState(false)
  const [unreadCount, setUnreadCount] = useState(0)

  useEffect(() => {
    let active = true
    api.get('auth/profile/')
      .then((response) => {
        if (active) setUser(response.data)
      })
      .catch(() => {
        localStorage.removeItem('access_token')
        localStorage.removeItem('refresh_token')
        if (active) navigate('/login', { replace: true })
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => { active = false }
  }, [navigate])

  useEffect(() => {
    if (!user) return undefined
    let active = true
    api.get('notifications/')
      .then((response) => {
        const payload = response.data
        const items = Array.isArray(payload) ? payload : payload?.results || []
        if (active) setUnreadCount(items.filter((item) => !item.is_read).length)
      })
      .catch(() => {})
    return () => { active = false }
  }, [user])

  const navigation = useMemo(
    () => groups.map((group) => ({
      ...group,
      items: group.items.filter((item) => {
        if (!item.roles.includes(user?.role)) return false
        if (user?.role === 'CLIENT' && !user.client) {
          return ['/dashboard', '/workspace/join-requests', '/workspace/notifications'].includes(item.path)
        }
        if (user?.role === 'CLIENT' && item.path === '/workspace/join-requests') return false
        return true
      }),
    })).filter((group) => group.items.length),
    [user],
  )

  const signOut = () => {
    localStorage.removeItem('access_token')
    localStorage.removeItem('refresh_token')
    navigate('/login', { replace: true })
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f6f8fc]">
        <div className="flex flex-col items-center gap-3">
          <div className="grid h-12 w-12 place-items-center rounded-2xl bg-blue-600 text-white shadow-lg shadow-blue-600/20">
            <BriefcaseBusiness size={23} />
          </div>
          <div className="h-1.5 w-32 overflow-hidden rounded-full bg-slate-200">
            <div className="h-full w-1/2 animate-pulse rounded-full bg-blue-600" />
          </div>
          <p className="text-sm font-medium text-slate-500">Preparing your workspace…</p>
        </div>
      </div>
    )
  }

  const title = getTitle(pathname)
  const fullName = [user.first_name, user.last_name].filter(Boolean).join(' ') || user.username
  const roleLabel = user.role?.replaceAll('_', ' ').toLowerCase()

  return (
    <div className="ws-app-shell min-h-screen bg-[#f6f8fc] text-slate-900">
      {mobileOpen && <button aria-label="Close navigation" onClick={() => setMobileOpen(false)} className="fixed inset-0 z-40 bg-slate-950/35 backdrop-blur-[2px] lg:hidden" />}

      <aside className={`fixed inset-y-0 left-0 z-50 flex flex-col border-r border-slate-200 bg-white text-slate-800 shadow-xl shadow-slate-900/5 transition-all duration-300 ${collapsed ? 'w-[84px]' : 'w-[264px]'} ${mobileOpen ? 'translate-x-0' : '-translate-x-full'} lg:translate-x-0`}>
        <div className={`flex h-[76px] shrink-0 items-center border-b border-slate-100 ${collapsed ? 'justify-center px-3' : 'justify-between px-5'}`}>
          <button onClick={() => navigate('/dashboard')} className="flex min-w-0 items-center gap-3 text-left" aria-label="Go to dashboard">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-blue-600 text-white shadow-md shadow-blue-600/20">
              <BriefcaseBusiness size={20} />
            </span>
            {!collapsed && <span className="min-w-0"><strong className="block text-[16px] font-bold tracking-tight text-slate-900">WorkSphere</strong><small className="mt-0.5 block text-[11px] font-medium text-slate-500">Work, in sync</small></span>}
          </button>
          {!collapsed && <button onClick={() => setMobileOpen(false)} className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-700 lg:hidden" aria-label="Close navigation"><X size={18} /></button>}
        </div>

        <nav aria-label="Main navigation" className="flex-1 space-y-6 overflow-y-auto px-3 py-5">
          {navigation.map((group) => (
            <div key={group.label}>
              {!collapsed && <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-[.1em] text-slate-400">{group.label}</p>}
              {collapsed && <div className="mx-auto mb-3 h-px w-8 bg-slate-200" />}
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon
                  const isNotification = item.path === '/workspace/notifications'
                  return (
                    <NavLink key={item.path} to={item.path} end onClick={() => setMobileOpen(false)} className={({ isActive }) => `group relative flex min-h-10 items-center gap-3 rounded-xl px-3 text-[14px] font-medium transition-colors ${isActive ? 'bg-blue-50 text-blue-700' : 'text-slate-600 hover:bg-slate-50 hover:text-slate-900'} ${collapsed ? 'justify-center px-0' : ''}`} title={collapsed ? item.label : undefined}>
                      <Icon size={18} strokeWidth={1.9} className="shrink-0" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                      {!collapsed && isNotification && unreadCount > 0 && <span className="ml-auto min-w-5 rounded-full bg-rose-100 px-1.5 py-0.5 text-center text-[11px] font-semibold text-rose-700">{unreadCount > 9 ? '9+' : unreadCount}</span>}
                      {collapsed && <span className="pointer-events-none absolute left-[calc(100%+12px)] z-[60] whitespace-nowrap rounded-lg bg-slate-900 px-2.5 py-1.5 text-xs font-semibold text-white opacity-0 shadow-xl transition group-hover:opacity-100">{item.label}</span>}
                    </NavLink>
                  )
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="shrink-0 border-t border-slate-100 p-3">
          <NavLink to="/profile" onClick={() => setMobileOpen(false)} className={({ isActive }) => `mb-2 flex items-center gap-3 rounded-xl px-2.5 py-2.5 transition hover:bg-slate-50 ${isActive ? 'bg-slate-50' : ''} ${collapsed ? 'justify-center px-0' : ''}`} title={collapsed ? 'My profile' : undefined}>
            {(user.profile_picture_url || user.profile_picture) ? <img src={user.profile_picture_url || user.profile_picture} alt="" className="h-9 w-9 shrink-0 rounded-full object-cover ring-1 ring-slate-200" /> : <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-blue-100 text-xs font-bold text-blue-700">{initials(user)}</span>}
            {!collapsed && <span className="min-w-0 flex-1"><strong className="block truncate text-[13px] font-semibold text-slate-800">{fullName}</strong><small className="mt-0.5 block truncate text-[11px] capitalize text-slate-500">{roleLabel}</small></span>}
            {!collapsed && <ChevronDown size={15} className="text-slate-400" />}
          </NavLink>
          <div className={`flex gap-1 ${collapsed ? 'flex-col' : ''}`}>
            <button onClick={() => setCollapsed((value) => !value)} className="hidden h-9 flex-1 items-center justify-center gap-2 rounded-lg text-xs font-medium text-slate-500 transition hover:bg-slate-100 hover:text-slate-800 lg:flex" title={collapsed ? 'Expand sidebar' : 'Collapse menu'}>
              {collapsed ? <ChevronRight size={16} /> : <><ChevronLeft size={16} /> Collapse menu</>}
            </button>
            <button onClick={signOut} className="flex h-9 flex-1 items-center justify-center gap-2 rounded-lg text-xs font-medium text-slate-500 transition hover:bg-rose-50 hover:text-rose-700" title="Sign out">
              <LogOut size={16} />{!collapsed && 'Sign out'}
            </button>
          </div>
        </div>
      </aside>

      <div className={`min-h-screen transition-[padding] duration-300 ${collapsed ? 'lg:pl-[84px]' : 'lg:pl-[264px]'}`}>
        <header className="sticky top-0 z-30 flex h-[72px] items-center gap-4 border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-7">
          <button onClick={() => { setCollapsed(false); setMobileOpen(true) }} className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-slate-200 text-slate-600 hover:bg-slate-50 lg:hidden" aria-label="Open navigation"><Menu size={19} /></button>
          <div className="min-w-0">
            <p className="hidden text-[11px] font-medium text-slate-400 sm:block">Your workspace</p>
            <h1 className="truncate text-xl font-semibold tracking-tight text-slate-900">{title}</h1>
          </div>
          <div className="ml-auto flex items-center gap-2">
            <NavLink to="/workspace/notifications" className="relative grid h-10 w-10 place-items-center rounded-xl text-slate-600 transition hover:bg-slate-100 hover:text-blue-700" aria-label="Notifications">
              <Bell size={19} />
              {unreadCount > 0 && <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white" />}
            </NavLink>
            <div className="hidden h-8 w-px bg-slate-200 sm:block" />
            <NavLink to="/profile" className="hidden items-center gap-2.5 rounded-xl px-2 py-1.5 transition hover:bg-slate-50 sm:flex">
              {(user.profile_picture_url || user.profile_picture) ? <img src={user.profile_picture_url || user.profile_picture} alt="" className="h-8 w-8 rounded-full object-cover" /> : <span className="grid h-8 w-8 place-items-center rounded-full bg-blue-100 text-[11px] font-bold text-blue-700">{initials(user)}</span>}
              <span className="max-w-40 text-left"><strong className="block truncate text-[13px] font-semibold text-slate-800">{fullName}</strong><small className="block truncate text-[11px] capitalize text-slate-500">{roleLabel}</small></span>
            </NavLink>
          </div>
        </header>
        <main className="mx-auto w-full max-w-[1500px] p-4 sm:p-6 xl:p-8">
          <Outlet context={{ user }} />
        </main>
      </div>
    </div>
  )
}

export default AppShell
