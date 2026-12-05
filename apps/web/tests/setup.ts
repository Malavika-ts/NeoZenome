import "@testing-library/react";
import { vi } from "vitest";

Element.prototype.scrollIntoView = vi.fn();

const navigationMocks = vi.hoisted(() => ({
  push: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
  search: "",
}));

vi.mock("next/navigation", () => {
  const router = {
    push: navigationMocks.push,
    replace: navigationMocks.replace,
    refresh: navigationMocks.refresh,
  };

  return {
    usePathname: () => "/discover",
    useRouter: () => router,
    useSearchParams: () => new URLSearchParams(navigationMocks.search),
  };
});

export { navigationMocks };
