import type { ReactNode } from 'react';
import { Link, Navigate, Outlet, useLocation } from 'react-router-dom';
import { Loader2, ShieldAlert } from 'lucide-react';
import type { UserRole } from '../api/types';
import { decideAccess } from '../auth/access';
import { useAuth } from '../context/auth';

function Checking() {
  return (
    <div className="flex min-h-full items-center justify-center p-8 text-muted" role="status">
      <Loader2 size={18} className="mr-2 animate-spin" aria-hidden /> Restoring your session…
    </div>
  );
}

function Forbidden() {
  return (
    <div className="card mx-auto mt-10 max-w-md text-center" role="alert">
      <ShieldAlert className="mx-auto mb-2 text-danger" aria-hidden />
      <h1 className="text-xl font-bold">You do not have access to this page</h1>
      <p className="mt-1 text-sm text-muted">Your account role does not include this area.</p>
      <Link to="/app" className="btn-primary mt-4 inline-flex">Back to dashboard</Link>
    </div>
  );
}

/**
 * Wrap routes that need a signed-in user. Pass `roles` to also restrict by role.
 * Used as a layout route (renders <Outlet/>) or around a single element.
 * The role check here is a convenience for the interface; the backend enforces roles on every request.
 */
export function RequireAuth({ roles, children }: { roles?: readonly UserRole[]; children?: ReactNode }) {
  const auth = useAuth();
  const location = useLocation();
  const decision = decideAccess(auth, roles);

  if (decision === 'loading') return <Checking />;
  // `from` lets the login page send the learner back to where they were heading.
  if (decision === 'login') return <Navigate to="/login" replace state={{ from: location.pathname + location.search }} />;
  if (decision === 'forbidden') return <Forbidden />;
  return <>{children ?? <Outlet />}</>;
}

/** Login and register pages: signed-in users are sent on to the app instead. */
export function PublicOnly({ children }: { children: ReactNode }) {
  const { isLoading, isAuthenticated } = useAuth();
  if (isLoading) return <Checking />;
  if (isAuthenticated) return <Navigate to="/app" replace />;
  return <>{children}</>;
}
