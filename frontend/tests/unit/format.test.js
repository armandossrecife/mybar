// Testes unitários de formatação e validação (node --test).
import assert from "node:assert/strict";
import { test } from "node:test";
import {
  bpDeTexto, celular, centavosDeTexto, cpfValido, dataHora, hojeISO, mascararCpf, minutosDesde, moeda, percentual, valorParaCampo,
} from "../../assets/js/core/format.js";

test("moeda formata centavos em reais", () => {
  assert.equal(moeda(11040), "R$ 110,40");
  assert.equal(moeda(0), "R$ 0,00");
  assert.equal(moeda(14852220), "R$ 148.522,20");
});

test("centavosDeTexto converte texto digitado em centavos inteiros", () => {
  assert.equal(centavosDeTexto("110,40"), 11040);
  assert.equal(centavosDeTexto("1.234,5"), 123450);
  assert.equal(centavosDeTexto("12"), 1200);
  assert.equal(centavosDeTexto("R$ 6,00"), 600);
  assert.equal(centavosDeTexto("0,07"), 7);
  assert.ok(Number.isNaN(centavosDeTexto("abc")));
  assert.ok(Number.isNaN(centavosDeTexto("1,234")));
  assert.ok(Number.isNaN(centavosDeTexto("")));
});

test("valorParaCampo é o inverso de centavosDeTexto", () => {
  for (const c of [0, 7, 600, 11040, 123450]) assert.equal(centavosDeTexto(valorParaCampo(c)), c);
  assert.equal(valorParaCampo(123450), "1234,50");
});

test("percentual e pontos-base", () => {
  assert.equal(percentual(1000), "10,00%");
  assert.equal(percentual(1550), "15,50%");
  assert.equal(bpDeTexto("15,5"), 1550);
  assert.equal(bpDeTexto("10%"), 1000);
});

test("CPF: máscara progressiva e dígitos verificadores", () => {
  assert.equal(mascararCpf("529"), "529");
  assert.equal(mascararCpf("5299822"), "529.982.2");
  assert.equal(mascararCpf("52998224725"), "529.982.247-25");
  assert.equal(mascararCpf("529.982.247-2599"), "529.982.247-25");
  assert.ok(cpfValido("529.982.247-25"));
  assert.ok(!cpfValido("529.982.247-26"));
  assert.ok(!cpfValido("111.111.111-11"));
  assert.ok(!cpfValido("123"));
});

test("celular formatado", () => {
  assert.equal(celular("86999990000"), "(86) 99999-0000");
  assert.equal(celular("8699"), "(86) 99");
});

test("datas no fuso do estabelecimento", () => {
  assert.equal(dataHora("2026-12-06T00:30:00Z"), "05/12/2026 21:30");
  assert.equal(dataHora(null), "—");
  assert.equal(minutosDesde("2026-12-05T12:00:00Z", Date.parse("2026-12-05T12:25:59Z")), 25);
  assert.equal(hojeISO(new Date(2026, 0, 9)), "2026-01-09");
});
