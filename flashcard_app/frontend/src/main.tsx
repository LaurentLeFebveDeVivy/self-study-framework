import { StrictMode, useEffect } from "react";
import { createRoot } from "react-dom/client";
import { createBrowserRouter, Outlet, RouterProvider } from "react-router";
import { AppShell } from "./components/AppShell";
import "./index.css";
import { BrowseScreen } from "./screens/BrowseScreen";
import { CardScreen } from "./screens/CardScreen";
import { DecksScreen } from "./screens/DecksScreen";
import { SettingsScreen } from "./screens/SettingsScreen";
import { StudyScreen } from "./screens/StudyScreen";
import { startSyncTriggers } from "./sync/engine";

function Root() {
  useEffect(() => {
    // Asks the browser not to evict study history under storage pressure.
    void navigator.storage?.persist?.();
    return startSyncTriggers();
  }, []);
  return <Outlet />;
}

const router = createBrowserRouter([
  {
    element: <Root />,
    children: [
      { path: "/study", element: <StudyScreen /> },
      {
        element: <AppShell />,
        children: [
          { path: "/", element: <DecksScreen /> },
          { path: "/decks/:course", element: <DecksScreen /> },
          { path: "/decks/:course/:chapter", element: <DecksScreen /> },
          { path: "/browse", element: <BrowseScreen /> },
          { path: "/cards/:id", element: <CardScreen /> },
          { path: "/settings", element: <SettingsScreen /> },
        ],
      },
    ],
  },
]);

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <RouterProvider router={router} />
  </StrictMode>,
);
