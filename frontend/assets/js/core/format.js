// Formatação pt-BR e conversões. Sem dependência de DOM: testado com `node --test` (tests/unit).

const BRL = new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" });
const NUM2 = new Intl.NumberFormat("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 11040 → "R$ 110,40" */
export function moeda(centavos) {
  return BRL.format((Number(centavos) || 0) / 100).replace(/ /g, " ");
}

/** "110,40" | "1.234,5" | "12" → centavos inteiros (NaN se inválido). */
export function centavosDeTexto(texto) {
  const limpo = String(texto ?? "").trim().replace(/^R\$\s*/, "").replace(/\./g, "").replace(",", ".");
  if (!/^\d+(\.\d{0,2})?$/.test(limpo)) return NaN;
  const [inteiro, frac = ""] = limpo.split(".");
  return Number(inteiro) * 100 + Number((frac + "00").slice(0, 2));
}

/** 11040 → "110,40" (para preencher campos de valor) */
export function valorParaCampo(centavos) {
  return NUM2.format((Number(centavos) || 0) / 100).replace(/\./g, "");
}

/** 1000 pontos-base → "10,00%" */
export function percentual(bp) {
  return `${NUM2.format((Number(bp) || 0) / 100)}%`;
}

/** "10,5" → 1050 pontos-base */
export function bpDeTexto(texto) {
  const c = centavosDeTexto(String(texto).replace("%", ""));
  return c;
}

export const somenteDigitos = (v) => String(v ?? "").replace(/\D/g, "");

/** Máscara progressiva de CPF enquanto o usuário digita. */
export function mascararCpf(v) {
  const d = somenteDigitos(v).slice(0, 11);
  return d.replace(/^(\d{3})(\d)/, "$1.$2").replace(/^(\d{3})\.(\d{3})(\d)/, "$1.$2.$3").replace(/\.(\d{3})(\d{1,2})$/, ".$1-$2");
}

/** Validação dos dígitos verificadores do CPF (mesma regra do backend). */
export function cpfValido(v) {
  const d = somenteDigitos(v);
  if (d.length !== 11 || /^(\d)\1{10}$/.test(d)) return false;
  for (const n of [9, 10]) {
    let soma = 0;
    for (let i = 0; i < n; i++) soma += Number(d[i]) * (n + 1 - i);
    if (((soma * 10) % 11) % 10 !== Number(d[n])) return false;
  }
  return true;
}

/** "86999990000" → "(86) 99999-0000" */
export function celular(v) {
  const d = somenteDigitos(v).slice(0, 11);
  if (d.length <= 2) return d;
  if (d.length <= 7) return `(${d.slice(0, 2)}) ${d.slice(2)}`;
  return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
}

const FUSO = "America/Fortaleza";
const DATA_HORA = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short", timeZone: FUSO });
const HORA = new Intl.DateTimeFormat("pt-BR", { timeStyle: "short", timeZone: FUSO });

export const dataHora = (iso) => (iso ? DATA_HORA.format(new Date(iso)).replace(",", "") : "—");
export const hora = (iso) => (iso ? HORA.format(new Date(iso)) : "—");

/** Minutos inteiros decorridos desde `iso`. */
export function minutosDesde(iso, agora = Date.now()) {
  return Math.max(0, Math.floor((agora - new Date(iso).getTime()) / 60000));
}

/** Data local AAAA-MM-DD (para campos <input type="date">). */
export function hojeISO(data = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${data.getFullYear()}-${p(data.getMonth() + 1)}-${p(data.getDate())}`;
}

export const STATUS_PEDIDO = {
  SOLICITADO: { rotulo: "Solicitado", cor: "secondary" },
  EM_PREPARO: { rotulo: "Em preparo", cor: "warning" },
  PRONTO: { rotulo: "Pronto", cor: "info" },
  ENTREGUE: { rotulo: "Entregue", cor: "success" },
  ESTORNADO: { rotulo: "Estornado", cor: "danger" },
};

export const STATUS_CONTA = {
  ABERTA: { rotulo: "Aberta", cor: "primary" },
  FECHADA: { rotulo: "Fechada", cor: "success" },
  CANCELADA: { rotulo: "Cancelada", cor: "secondary" },
};

export const PERFIS = { ADMIN: "Administrador", GARCOM: "Garçom", COZINHA: "Cozinha", BALCAO: "Atendente de Balcão" };
export const FORMAS = { PIX: "Pix", CREDITO: "Cartão de crédito", DEBITO: "Cartão de débito", DINHEIRO: "Dinheiro" };
