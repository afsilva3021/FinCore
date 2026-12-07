// Espelha as regras de senha do servidor (fincore.application.identity.password_problems)
// apenas para dar retorno imediato; a validação que vale é a do servidor.
export function passwordIsStrong(password, { email = '', fullName = '' } = {}) {
  const classes = [/\p{Ll}/u, /\p{Lu}/u, /\p{Nd}/u, /[^\p{L}\p{N}]/u].filter((pattern) =>
    pattern.test(password),
  ).length;
  const lowered = password.toLowerCase();
  const emailName = email.split('@')[0].toLowerCase();
  const names = fullName.toLowerCase().split(/\s+/);
  const personal = [emailName, ...names].filter((item) => item.length >= 4);
  return (
    password.length >= 12 &&
    password.length <= 128 &&
    classes >= 3 &&
    new Set([...password]).size >= 5 &&
    !personal.some((item) => lowered.includes(item))
  );
}
