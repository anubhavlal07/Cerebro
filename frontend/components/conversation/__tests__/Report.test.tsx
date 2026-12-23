import { fireEvent, render, screen } from "@testing-library/react";

import { Report } from "../Report";

jest.mock("react-markdown", () => ({
  __esModule: true,
  default: ({ children, components }: { children: string; components: { p: (props: { children: string }) => React.ReactNode } }) =>
    components.p({ children }),
}));
jest.mock("remark-gfm", () => ({ __esModule: true, default: () => null }));

it("links every source in grouped and ranged citations", () => {
  const onCite = jest.fn();
  render(<Report reportText="Claim [1, 3] and more [5–7]." findings={[]} critique={null} isStreaming={false} metaLabel="final" onCite={onCite} />);
  for (const n of [1, 3, 5, 6, 7]) {
    fireEvent.click(screen.getByRole("button", { name: `Jump to source ${n}` }));
    expect(onCite).toHaveBeenLastCalledWith(n);
  }
});
