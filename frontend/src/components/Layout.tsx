import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { atlasApi } from "../api/atlas";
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
  const [verifyNotice, setVerifyNotice] = useState<string | null>(null);
  const [sendingVerify, setSendingVerify] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const { data: notificationFeed } = useQuery({
    queryKey: ["notification-feed"],
    queryFn: () => atlasApi.getNotificationFeed(),
    enabled: Boolean(user),
    staleTime: 60_000,
    retry: false,
  });
  const notificationCount = notificationFeed?.total_count ?? 0;

  async function handleResendVerification() {
    setSendingVerify(true);
    setVerifyNotice(null);
    try {
      const res = await atlasApi.resendVerification();
      setVerifyNotice(res.detail);
    } catch {
      setVerifyNotice("Could not send verification email right now.");
    } finally {
      setSendingVerify(false);
    }
  }

  const navItems = user?.is_admin
    ? [...NAV_ITEMS, { to: "/admin", label: "Admin" }]
    : NAV_ITEMS;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <NavLink
            to="/recommendations"
            className="brand"
            style={{ display: "inline-flex", alignItems: "center", gap: "0.5rem" }}
          >
            <img
              src="/favicon.svg"
              alt=""
              width={26}
              height={26}
              style={{ borderRadius: "6px", display: "block" }}
            />
            <span>KinetRole</span>
          </NavLink>
          <button
            type="button"
            className="nav-toggle"
            aria-expanded={mobileMenuOpen}
            aria-label="Toggle navigation menu"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
          >
            {mobileMenuOpen ? "✕ Close" : "☰ Menu"}
          </button>
          <div className={mobileMenuOpen ? "nav-drawer open" : "nav-drawer"}>
            <nav className="nav-links">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    isActive ? "nav-link active" : "nav-link"
                  }
                >
                  {item.label}
                  {item.to === "/notifications" && notificationCount > 0 && (
                    <span
                      className="badge badge-accent"
                      style={{
                        marginLeft: "0.4rem",
                        padding: "0.1rem 0.45rem",
                        fontSize: "0.72rem",
                      }}
                    >
                      {notificationCount}
                    </span>
                  )}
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
        </div>
      </header>
      <main className="main-content">
        {user && user.is_verified === false && (
          <div className="alert-info item-header" style={{ marginBottom: "1rem" }}>
            <span>
              {verifyNotice ?? "Please verify your email address."}
            </span>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={sendingVerify}
              onClick={handleResendVerification}
            >
              {sendingVerify ? "Sending..." : "Resend Verification Email"}
            </button>
          </div>
        )}
        <Outlet />
      </main>
    </div>
  );
}
