import { Navigate, Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { useAuth } from './hooks/useAuth';
import { Spinner } from './components/primitives';
import LoginPage from './pages/LoginPage';
import DashboardPage from './pages/DashboardPage';
import CustomersPage from './pages/CustomersPage';
import CustomerDetailPage from './pages/CustomerDetailPage';
import CustomerFormPage from './pages/CustomerFormPage';
import ProductsPage from './pages/ProductsPage';
import ProductFormPage from './pages/ProductFormPage';
import SalesPage from './pages/SalesPage';
import SalesCreatePage from './pages/SalesCreatePage';
import SalesDetailPage from './pages/SalesDetailPage';
import ActivityPage from './pages/ActivityPage';
import SuppliersPage from './pages/SuppliersPage';
import SupplierFormPage from './pages/SupplierFormPage';
import SupplierDetailPage from './pages/SupplierDetailPage';
import PurchaseOrdersPage from './pages/PurchaseOrdersPage';
import PurchaseOrderFormPage from './pages/PurchaseOrderFormPage';
import PurchaseOrderDetailPage from './pages/PurchaseOrderDetailPage';
import FollowUpsPage from './pages/FollowUpsPage';
import InventoryMovementsPage from './pages/InventoryMovementsPage';
import AutomationDashboardPage from './pages/AutomationDashboardPage';
import EventExplorerPage from './pages/EventExplorerPage';
import WorkflowsPage from './pages/WorkflowsPage';
import NotificationCenterPage from './pages/NotificationCenterPage';
import WebhooksPage from './pages/WebhooksPage';

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, initializing } = useAuth();
  if (initializing) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner label="Loading…" />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  return <>{children}</>;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route path="/" element={<DashboardPage />} />
        <Route path="/customers" element={<CustomersPage />} />
        <Route path="/customers/new" element={<CustomerFormPage />} />
        <Route path="/customers/:id" element={<CustomerDetailPage />} />
        <Route path="/customers/:id/edit" element={<CustomerFormPage />} />
        <Route path="/products" element={<ProductsPage />} />
        <Route path="/products/new" element={<ProductFormPage />} />
        <Route path="/products/:id/edit" element={<ProductFormPage />} />
        <Route path="/sales" element={<SalesPage />} />
        <Route path="/sales/new" element={<SalesCreatePage />} />
        <Route path="/sales/:id" element={<SalesDetailPage />} />
        <Route path="/activity" element={<ActivityPage />} />
        <Route path="/suppliers" element={<SuppliersPage />} />
        <Route path="/suppliers/new" element={<SupplierFormPage />} />
        <Route path="/suppliers/:id" element={<SupplierDetailPage />} />
        <Route path="/suppliers/:id/edit" element={<SupplierFormPage />} />
        <Route path="/purchase-orders" element={<PurchaseOrdersPage />} />
        <Route path="/purchase-orders/new" element={<PurchaseOrderFormPage />} />
        <Route path="/purchase-orders/:id" element={<PurchaseOrderDetailPage />} />
        <Route path="/follow-ups" element={<FollowUpsPage />} />
        <Route path="/inventory/movements" element={<InventoryMovementsPage />} />
        <Route path="/automation" element={<AutomationDashboardPage />} />
        <Route path="/automation/events" element={<EventExplorerPage />} />
        <Route path="/automation/workflows" element={<WorkflowsPage />} />
        <Route path="/automation/webhooks" element={<WebhooksPage />} />
        <Route path="/notifications" element={<NotificationCenterPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
