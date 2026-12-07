// Token CSRF da sessão, vindo dos props compartilhados (`props.csrf`). O cliente Inertia o
// envia no cabeçalho X-CSRF-Token em toda visita; o servidor compara com o cookie assinado.
let token = '';

export function rememberCsrf(value) {
  if (typeof value === 'string') token = value;
}

export function withCsrfHeader(headers = {}) {
  return token ? { ...headers, 'X-CSRF-Token': token } : headers;
}
