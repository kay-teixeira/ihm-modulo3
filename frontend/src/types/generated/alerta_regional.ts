/* eslint-disable */
/** Gerado por npm run gen:types — não editar. */

export type AlertaId = string;
export type Tipo = "REGIONAL";
export type Uri = "105/1";
export type Estado = "ATIVO" | "NORMALIZADO";
export type Reconhecido = boolean;
export type AreaAfetada = string;
export type ForaDeFoco = boolean;
export type VisivelNoMapa = boolean;
export type CausaRaiz = string;
export type RegraDisparada = string;
export type QtdConsumidoresAbertura = number;
export type QtdConsumidoresRestabelecimento = number | null;
export type Poligono = [number | number, number | number][] | null;
export type PoligonoUltimo = [number | number, number | number][] | null;
export type Marcador = [number | number, number | number] | null;
export type IdAlarmeAbertura = number;
export type IdAlarmeRestabelecimento = number | null;
export type TsAberturaSrc = string;
export type TsRestabelecimentoSrc = string | null;
export type DuracaoS = number | null;
export type RxAberturaIso = string;
export type Atualizacoes = number;

export interface AlertaRegional {
  alerta_id: AlertaId;
  tipo: Tipo;
  uri: Uri;
  estado: Estado;
  reconhecido: Reconhecido;
  area_afetada: AreaAfetada;
  fora_de_foco: ForaDeFoco;
  visivel_no_mapa: VisivelNoMapa;
  causa_raiz: CausaRaiz;
  regra_disparada: RegraDisparada;
  qtd_consumidores_abertura: QtdConsumidoresAbertura;
  qtd_consumidores_restabelecimento: QtdConsumidoresRestabelecimento;
  poligono: Poligono;
  poligono_ultimo: PoligonoUltimo;
  marcador: Marcador;
  id_alarme_abertura: IdAlarmeAbertura;
  id_alarme_restabelecimento: IdAlarmeRestabelecimento;
  ts_abertura_src: TsAberturaSrc;
  ts_restabelecimento_src: TsRestabelecimentoSrc;
  duracao_s: DuracaoS;
  rx_abertura_iso: RxAberturaIso;
  atualizacoes: Atualizacoes;
  [k: string]: unknown;
}
