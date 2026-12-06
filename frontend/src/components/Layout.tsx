import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  Bell,
  Boxes,
  Building2,
  CalendarClock,
  ClipboardList,
  Globe,
  History,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Truck,
  Users,
  Workflow,
  X,
  Zap,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { api } from '../services/api';

function NotificationBell() {
  const [count, setCount] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const { data } = await api.get<{ count: number }>('/notifications/unread-count');
        if (active) setCount(data.count);
      } catch {
        /* unread badge is best-effort */
      }
    };
    load();
    const timer = window.setInterval(load, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const label = count > 0 ? `Notifications, ${count} unread` : 'Notifications';
  return (
    <Link
      to='/notifications'
      className='relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-700'
      aria-label={label}
    >
      <Bell className='h-5 w-5' />
      {count > 0 && (
        <span className='absolute -right-0.5 -top-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[10px] font-bold text-white'>
          {count > 99 ? '99+' : count}
        </span>
      )}
    </Link>
  );
}

const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/customers', label: 'Customers', icon: Users, end: false },
  { to: '/products', label: 'Inventory', icon: Boxes, end: false },
  { to: '/sales', label: 'Sales Orders', icon: Truck, end: false },
  { to: '/purchase-orders', label: 'Purchase Orders', icon: ClipboardList, end: false },
  { to: '/suppliers', label: 'Suppliers', icon: Building2, end: false },
  { to: '/inventory/movements', label: 'Inventory Movements', icon: History, end: false },
  { to: '/follow-ups', label: 'Follow-ups', icon: CalendarClock, end: false },
  { to: '/activity', label: 'Activity', icon: Activity, end: false },
  { to: '/automation', label: 'Automation', icon: Zap, end: true },
  { to: '/automation/events', label: 'Events', icon: ListChecks, end: false },
  { to: '/automation/workflows', label: 'Workflows', icon: Workflow, end: false },
  { to: '/automation/webhooks', label: 'Webhooks', icon: Globe, end: false },
  { to: '/notifications', label: 'Notifications', icon: Bell, end: false },
];

export function Layout() {
  const { user, signOut } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const handleLogout = () => {
    signOut();
    navigate('/login', { replace: true });
  };

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-3 px-5 py-5">
        <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-brand-600 text-white">
          <Truck className="h-5 w-5" />
        </div>
        <div>
          <p className="text-sm font-bold text-white">FleetParts</p>
          <p className="text-[11px] text-slate-400">Operations Demo</p>
        </div>
      </div>

      <nav className="mt-2 flex-1 space-y-1 px-3">
        {NAV_ITEMS.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                isActive
                  ? 'bg-brand-600/20 text-white'
                  : 'text-slate-300 hover:bg-white/5 hover:text-white'
              }`
            }
          >
            <item.icon className="h-5 w-5" />
            {item.label}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 px-5 py-4">
        <p className="text-[11px] text-slate-500">
          Fictional demo — not a production system.
        </p>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 bg-slate-900 lg:block">
        {sidebar}
      </aside>

      {/* Mobile sidebar */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true">
          <div
            className="absolute inset-0 bg-slate-900/60"
            onClick={() => setSidebarOpen(false)}
          />
          <aside className="absolute inset-y-0 left-0 w-64 bg-slate-900 shadow-xl">
            <button
              type="button"
              className="absolute right-3 top-4 text-slate-400 hover:text-white"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close menu"
            >
              <X className="h-5 w-5" />
            </button>
            {sidebar}
          </aside>
        </div>
      )}

      <div className="lg:pl-64">
        {/* Top bar */}
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="btn-ghost !px-2 lg:hidden"
              onClick={() => setSidebarOpen(true)}
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm text-slate-400">Commercial spare parts management</span>
          </div>

          <div className="flex items-center gap-4">
            <NotificationBell />
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium text-slate-700">{user?.full_name}</p>
              <p className="text-xs text-slate-400">@{user?.username}</p>
            </div>
            <button type="button" className="btn-secondary" onClick={handleLogout}>
              <LogOut className="h-4 w-4" />
              Logout
            </button>
          </div>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
