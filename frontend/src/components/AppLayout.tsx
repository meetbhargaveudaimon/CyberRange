import { useState } from 'react';
import { NavLink, Outlet, Link, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard, Map, GraduationCap, FlaskConical, Flag, Target, BarChart3, Trophy, User, Settings, LifeBuoy,
  ShieldCheck, LogOut, Menu, PanelLeftClose, PanelLeftOpen, X,
} from 'lucide-react';
import ThemeSelector from './ThemeSelector';
import GlobalSearch from './GlobalSearch';
import { useAuth } from '../context/auth';
import { useGame } from '../context/game';
import { RankBadge, StreakChip, XpChip } from './game';
import { levelFor, rankFor } from '../lib/game';

const groups = [
  { title: 'Learning', items: [
    { to: '/app', label: 'Dashboard', Icon: LayoutDashboard, end: true },
    { to: '/app/roadmap', label: 'My Roadmap', Icon: Map },
    { to: '/app/academy', label: 'Cyber Academy', Icon: GraduationCap },
  ] },
  { title: 'Practice', items: [
    { to: '/app/labs', label: 'Virtual Labs', Icon: FlaskConical },
    { to: '/app/ctf', label: 'CTF Arena', Icon: Flag },
    { to: '/app/missions', label: 'Missions', Icon: Target },
  ] },
  { title: 'Performance', items: [
    { to: '/app/skills', label: 'My Skills', Icon: BarChart3 },
    { to: '/app/achievements', label: 'Badges', Icon: Trophy },
  ] },
  { title: 'Account', items: [
    { to: '/app/profile', label: 'Profile', Icon: User },
    { to: '/app/settings', label: 'Settings', Icon: Settings },
    { to: '/app/help', label: 'Help and Support', Icon: LifeBuoy },
  ] },
];

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const game = useGame();
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const isAdmin = user?.role === 'admin';
  const initial = (user?.full_name ?? '?').trim()[0]?.toUpperCase() ?? '?';
  const signOutNow = () => { logout(); navigate('/', { replace: true }); };
  const lv = levelFor(game.xp);
  const rank = rankFor(lv.level);

  const nav = (isCollapsed: boolean, onNavigate?: () => void) => (
    <nav className="flex-1 overflow-y-auto px-3 pb-4" aria-label="Main">
      {groups.map((g) => (
        <div key={g.title} className="mt-4">
          {!isCollapsed && <p className="px-3 pb-1 text-xs font-semibold text-muted">{g.title}</p>}
          {g.items.map(({ to, label, Icon, end }) => (
            <NavLink
              key={to} to={to} end={end} onClick={onNavigate} title={label} aria-label={label}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium ${isActive ? 'bg-accent text-white dark:text-bg' : 'text-muted hover:bg-surface2 hover:text-ink'}`
              }
            >
              <Icon size={18} aria-hidden />
              {!isCollapsed && label}
            </NavLink>
          ))}
        </div>
      ))}
      {/* Convenience only: the /app/admin route itself is protected by RequireAuth (admin) and the backend. */}
      {isAdmin && <div className="mt-4 border-t border-line pt-4">
        <NavLink to="/app/admin" onClick={onNavigate} title="Administration" aria-label="Administration"
          className={({ isActive }) => `flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium ${isActive ? 'bg-accent text-white dark:text-bg' : 'text-muted hover:bg-surface2 hover:text-ink'}`}>
          <ShieldCheck size={18} aria-hidden />
          {!isCollapsed && 'Administration'}
        </NavLink>
      </div>}
    </nav>
  );

  const brand = (
    <Link to="/app" className="flex items-center gap-2 px-5 py-4 font-display text-xl font-extrabold">
      <ShieldCheck className="text-accent" aria-hidden /> <span>CyberRange</span>
    </Link>
  );


  const rankCard = (isCollapsed: boolean) => (
    <Link to="/app/profile" className={`mx-3 mb-1 flex items-center gap-3 rounded-2xl border border-line bg-surface2/60 p-3 hover:border-accent/60 ${isCollapsed ? 'justify-center' : ''}`} aria-label={`Level ${lv.level} ${rank.name}, ${lv.toNext} XP to next level. Open profile`}>
      <RankBadge xp={game.xp} size={isCollapsed ? 38 : 52} />
      {!isCollapsed && (
        <span className="min-w-0">
          <span className="block font-display text-base font-bold leading-tight">{rank.name}</span>
          <span className="block text-xs text-muted">Level {lv.level} · {lv.toNext} XP to go</span>
        </span>
      )}
    </Link>
  );

  return (
    <div className="flex h-full">
      {/* Desktop sidebar */}
      <aside className={`hidden shrink-0 flex-col border-r border-line bg-surface md:flex ${collapsed ? 'w-[68px]' : 'w-64'}`}>
        {collapsed ? <div className="flex justify-center py-4"><ShieldCheck className="text-accent" aria-hidden /></div> : brand}
        {rankCard(collapsed)}
        {nav(collapsed)}
      </aside>

      {/* Mobile drawer */}
      {drawer && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setDrawer(false)} />
          <aside className="absolute inset-y-0 left-0 flex w-64 flex-col bg-surface">
            <div className="flex items-center justify-between pr-3">{brand}
              <button onClick={() => setDrawer(false)} aria-label="Close menu" className="p-2"><X size={18} /></button>
            </div>
            {rankCard(false)}
            {nav(false, () => setDrawer(false))}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-line bg-surface px-4 py-2.5">
          <button className="md:hidden" onClick={() => setDrawer(true)} aria-label="Open menu"><Menu size={20} /></button>
          <button className="hidden md:block text-muted hover:text-ink" onClick={() => setCollapsed((c) => !c)} aria-label="Toggle sidebar">
            {collapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
          </button>
          <GlobalSearch />
          <div className="ml-auto flex items-center gap-2 sm:gap-3">
            <StreakChip streak={game.streak} todayXp={game.todayXp} />
            <span className="hidden sm:inline-flex"><XpChip xp={game.xp} /></span>
            <ThemeSelector />
            <Link to="/app/profile" className="flex h-9 w-9 items-center justify-center rounded-full bg-accent text-sm font-bold text-white dark:text-bg" aria-label={`Profile: ${user?.full_name ?? ""}`}>
              {initial}
            </Link>
            <button onClick={signOutNow} className="rounded-lg p-2 text-muted hover:bg-surface2 hover:text-ink" aria-label="Sign out" title="Sign out"><LogOut size={18} /></button>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto p-4 md:p-8" style={{ backgroundImage: 'radial-gradient(rgb(var(--c-line)) 1px, transparent 1px)', backgroundSize: '24px 24px' }}>
          <div className="mx-auto max-w-6xl"><Outlet /></div>
        </main>
      </div>
    </div>
  );
}
