import { csv } from "./models.mjs";

export const outcomesTable = (rows, headings) => {
  const table = node("table");
  table.createTHead().append(node("tr", "", headings.map((heading) => {
    const cell = node("th", heading);
    cell.scope = "col";
    return cell;
  })));
  const body = table.createTBody();
  for (const [label, ...values] of rows) {
    const title = node("th", label);
    title.scope = "row";
    body.append(node("tr", "", [title, ...values.map((value) => value instanceof Node ? node("td", "", [value]) : node("td", value))]));
  }
  return table;
};

export function node(tag, label = "", children = []) {
  const element = document.createElement(tag);
  element.textContent = label;
  element.append(...children);
  return element;
}

export function link(label, url) {
  const anchor = node("a", label);
  anchor.href = url;
  return anchor;
}

export function downloadCsv(filename, rows) {
  const url = URL.createObjectURL(new Blob([csv(rows)], { type: "text/csv;charset=utf-8" }));
  const anchor = link("", url);
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
