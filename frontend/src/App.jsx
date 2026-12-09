import { useEffect, useMemo, useState } from 'react';
import {
  BedDouble,
  Car,
  Database,
  LayoutDashboard,
  LogOut,
  Settings,
  Utensils,
} from 'lucide-react';
import { Heading, Skeleton, Text } from './components/atoms';
import { ErrorBoundary } from './components/ErrorBoundary';
import { GlobalSearch } from './components/molecules';
import { AdminSidebar, AdminTopbar } from './components/organisms';
import { AdminTemplate } from './components/templates';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ConfirmProvider, useConfirm } from './context/ConfirmContext';
import { ToastProvider } from './context/ToastContext';
import { usePersistedState } from './hooks/usePersistedState';
import { AdminSettingsPage } from './pages/AdminSettingsPage';
import { CateringPage } from './pages/CateringPage';
import { DashboardPage } from './pages/DashboardPage';
import { LoginPage } from './pages/LoginPage';
import { MastersPage } from './pages/MastersPage';
import { MessPage } from './pages/MessPage';
import { VehiclesPage } from './pages/VehiclesPage';
import { getInitials } from './utils/format';

const PAGE_TITLES = {
  dashboard: {
    title: 'Camp, Catering & LV Operations Dashboard',
    subtitle: 'Monitor mess bed occupancy, daily shift meal boxes, and Light Vehicle availability',
  },
  mess: {
    title: 'Mess Room Bookings & Check-In',
    subtitle: 'Book mess rooms for employees arriving on site, assign beds, and track check-in/out',
  },
  catering: {
    title: 'Shift Meal Box Catering',
    subtitle: 'Book Shift 1 & Shift 2 meal boxes by slot and drop point, plus daily kitchen prep sheet',
  },
  vehicles: {
    title: 'Light Vehicle (LV) Borrowing & Dispatch',
    subtitle: 'Request operational Light Vehicles, approve dispatch with odometer check, and record returns',
  },
  masters: {
    title: 'Camp Blocks, Rooms, Drop Points & LV Fleet',
    subtitle: 'Manage site mess rooms, catering delivery points, Light Vehicle fleet, sites, and departments',
  },
  settings: {
    title: 'Users, Passwords & Dynamic Roles',
    subtitle: 'Manage employee accounts, reset passwords, and configure dynamic RBAC permissions',
  },
};

function AuthenticatedShell() {
  const { user, logout, hasPermission } = useAuth();
  const confirm = useConfirm();

  const canDashboard = hasPermission('dashboard:view');
  const canMess = hasPermission('mess:book') || hasPermission('mess:view_all') || hasPermission('mess:manage');
  const canCatering =
    hasPermission('catering:book') || hasPermission('catering:view_all') || hasPermission('catering:manage');
  const canVehicles =
    hasPermission('vehicle:book') || hasPermission('vehicle:view_all') || hasPermission('vehicle:manage');
  const canMasters = hasPermission('master:manage');
  const canSettings = hasPermission('rbac:manage');

  const defaultTab = canDashboard ? 'dashboard' : 'mess';

  const [activeTab, setActiveTab] = usePersistedState('active_tab', defaultTab, 'tab');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [jumpSearch, setJumpSearch] = useState({ tab: '', term: '', nonce: 0 });

  useEffect(() => {
    const allowed = new Set();
    if (canDashboard) allowed.add('dashboard');
    if (canMess) allowed.add('mess');
    if (canCatering) allowed.add('catering');
    if (canVehicles) allowed.add('vehicles');
    if (canMasters) allowed.add('masters');
    if (canSettings) allowed.add('settings');

    if (allowed.size > 0 && !allowed.has(activeTab)) {
      setActiveTab(defaultTab);
    }
  }, [activeTab, canDashboard, canMess, canCatering, canVehicles, canMasters, canSettings, defaultTab, setActiveTab]);

  const handleGlobalSearchSelect = (targetTab, searchTerm) => {
    setActiveTab(targetTab);
    setJumpSearch({ tab: targetTab, term: searchTerm, nonce: Date.now() });
  };

  const handleLogout = async () => {
    const ok = await confirm({
      title: 'Sign Out of Workspace?',
      message: 'Are you sure you want to sign out of your CampFlow account?',
      confirmLabel: 'Sign Out',
      variant: 'danger',
    });
    if (ok) logout();
  };

  const sidebarGroups = useMemo(() => {
    const opsItems = [];
    if (canDashboard) opsItems.push({ key: 'dashboard', label: 'Camp Dashboard', icon: LayoutDashboard });
    if (canMess) opsItems.push({ key: 'mess', label: 'Mess Room Booking', icon: BedDouble });
    if (canCatering) opsItems.push({ key: 'catering', label: 'Shift Meal Boxes', icon: Utensils });
    if (canVehicles) opsItems.push({ key: 'vehicles', label: 'Light Vehicles (LV)', icon: Car });

    const sysItems = [];
    if (canMasters) sysItems.push({ key: 'masters', label: 'Rooms & LV Fleet', icon: Database });
    if (canSettings) sysItems.push({ key: 'settings', label: 'Users & Roles', icon: Settings });
    sysItems.push({ key: 'logout', label: 'Sign Out', icon: LogOut });

    return [
      { title: 'Camp & Site Services', items: opsItems },
      { title: 'System & Masters', items: sysItems },
    ];
  }, [canDashboard, canMess, canCatering, canVehicles, canMasters, canSettings]);

  const handleNavSelect = (key) => {
    if (key === 'logout') {
      handleLogout();
      return;
    }
    setActiveTab(key);
  };

  const meta = PAGE_TITLES[activeTab] || PAGE_TITLES.mess;

  return (
    <AdminTemplate
      sidebar={
        <AdminSidebar
          brandName="CampFlow"
          groups={sidebarGroups}
          activeKey={activeTab}
          onSelect={handleNavSelect}
          mobileOpen={mobileMenuOpen}
          onCloseMobile={() => setMobileMenuOpen(false)}
          user={{
            initials: getInitials(user.full_name),
            name: user.full_name,
            role: (user.roles || []).map((r) => r.name).join(', ') || 'Employee',
          }}
        />
      }
      topbar={
        <AdminTopbar
          searchSlot={<GlobalSearch onSelectResult={handleGlobalSearchSelect} />}
          primaryActionLabel="Book Meal Box"
          onPrimaryAction={() => setActiveTab('catering')}
          onNotificationClick={() => setActiveTab('mess')}
          hasUnreadNotifications={false}
          onOpenMobileMenu={() => setMobileMenuOpen(true)}
        />
      }
      pageHeader={
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <Heading as="h1" size="lg">
              {meta.title}
            </Heading>
            <Text size="sm" tone="muted" className="mt-0.5">
              {meta.subtitle}
            </Text>
          </div>
        </div>
      }
    >
      <div key={activeTab} className="page-enter">
        {activeTab === 'dashboard' && <DashboardPage onNavigate={setActiveTab} />}
        {activeTab === 'mess' && (
          <MessPage
            initialSearch={jumpSearch.tab === 'mess' ? jumpSearch.term : ''}
            searchNonce={jumpSearch.tab === 'mess' ? jumpSearch.nonce : 0}
          />
        )}
        {activeTab === 'catering' && (
          <CateringPage
            initialSearch={jumpSearch.tab === 'catering' ? jumpSearch.term : ''}
            searchNonce={jumpSearch.tab === 'catering' ? jumpSearch.nonce : 0}
          />
        )}
        {activeTab === 'vehicles' && (
          <VehiclesPage
            initialSearch={jumpSearch.tab === 'vehicles' ? jumpSearch.term : ''}
            searchNonce={jumpSearch.tab === 'vehicles' ? jumpSearch.nonce : 0}
          />
        )}
        {activeTab === 'masters' && <MastersPage />}
        {activeTab === 'settings' && <AdminSettingsPage />}
      </div>
    </AdminTemplate>
  );
}

function AppGate() {
  const { isAuthenticated, initializing } = useAuth();
  if (initializing) {
    return (
      <div className="min-h-screen bg-canvas flex items-center justify-center p-6">
        <div className="w-full max-w-[360px] bg-surface shadow-sm p-6 flex flex-col gap-3">
          <Skeleton className="h-6 w-36" />
          <Skeleton className="h-4 w-full" />
          <Skeleton className="h-4 w-2/3" />
        </div>
      </div>
    );
  }
  return isAuthenticated ? <AuthenticatedShell /> : <LoginPage />;
}

export default function App() {
  return (
    <ErrorBoundary>
      <ToastProvider>
        <AuthProvider>
          <ConfirmProvider>
            <AppGate />
          </ConfirmProvider>
        </AuthProvider>
      </ToastProvider>
    </ErrorBoundary>
  );
}
