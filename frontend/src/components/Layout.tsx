import { NavLink, Outlet } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export function Layout() {
  const { user, logout } = useAuth();
  return (
    <div className="app">
      <header className="topbar">
        <span className="brand">Mini-SRM</span>
        <nav>
          <NavLink to="/requests">Заявки</NavLink>
          <NavLink to="/kanban">Канбан</NavLink>
          <NavLink to="/catalog">Справочники</NavLink>
        </nav>
        <div className="spacer" />
        {user && (
          <div className="user">
            <span>
              {user.full_name} · <b>{user.role}</b>
            </span>
            <button onClick={logout}>Выйти</button>
          </div>
        )}
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
