// Console reporting shared by the validate and conformance commands.

const USE_COLOR = process.stdout.isTTY && !process.env.NO_COLOR;

const paint = (code, text) => (USE_COLOR ? `[${code}m${text}[0m` : text);

export const green = (text) => paint("32", text);
export const red = (text) => paint("31", text);
export const yellow = (text) => paint("33", text);
export const dim = (text) => paint("2", text);
export const bold = (text) => paint("1", text);

export const PASS = green("PASS");
export const FAIL = red("FAIL");
export const WARN = yellow("WARN");

export function heading(text) {
  console.log(`\n${bold(text)}`);
  console.log(dim("-".repeat(text.length)));
}

export function line(status, name, note) {
  console.log(`  ${status}  ${name}${note ? ` ${dim(note)}` : ""}`);
}

export function detail(text) {
  console.log(`         ${dim(text)}`);
}

export function summary(label, failures) {
  console.log("");
  if (failures === 0) {
    console.log(green(`${label}: all checks passed`));
  } else {
    console.log(red(`${label}: ${failures} check${failures === 1 ? "" : "s"} failed`));
  }
  return failures === 0 ? 0 : 1;
}
