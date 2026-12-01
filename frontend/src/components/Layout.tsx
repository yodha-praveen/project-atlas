import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth/useAuth";

const NAV_ITEMS = [
  { to: "/recommendations", label: "Recommendations" },
  { to: "/opportunities", label: "Opportunities" },
  { to: "/startups", label: "Startups" },
  { to: "/saved", label: "Saved" },
  { to: "/applications", label: "Applications" },
  { to: "/notifications", label: "Notifications" },
  { to: "/profile", label: "Profile" },
];

export function Layout() {
  const { user, logout } = useAuth();

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink to="/recommendations" className="brand">
            Project Atlas
          </NavLink>
          <nav className="nav-links">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                className={({ isActive }) =>
                  isActive ? "nav-link active" : "nav-link"
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
          <div className="topbar-user">
            <span className="user-name">{user?.full_name}</span>
            <button type="button" className="btn btn-secondary" onClick={logout}>
              Logout
            </button>
          </div>
        </div>
      </header>
      <main className="main-content">
        <Outlet />
      </main>
    </div>
  );
}
