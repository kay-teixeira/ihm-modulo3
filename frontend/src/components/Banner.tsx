import { useStore } from "@/state/store";
import { isAtuacao, isProtecao, isRegional } from "@/types/domain";

export function Banner() {
  const { state, focusAlerta, dispatch } = useStore();
  const id = state.bannerAlertaId;
  if (!id) return null;
  const alerta = state.alertasById[id];
  if (!alerta || alerta.estado !== "ATIVO" || alerta.reconhecido) {
    return null;
  }

  let texto: string | null = null;
  let canFocus = false;

  if (isRegional(alerta) && !alerta.fora_de_foco) {
    texto = `Alarme regional ${alerta.alerta_id}: ${alerta.causa_raiz} em ${alerta.area_afetada} (${alerta.qtd_consumidores_abertura} consumidores) — clique para centralizar`;
    canFocus = true;
  } else if (isProtecao(alerta)) {
    texto = `Proteção ${alerta.alerta_id}: MU ${alerta.idMU} · ${alerta.tipo_falha} · ${alerta.status_evento}`;
  } else if (isAtuacao(alerta)) {
    texto = `Falha de atuação ${alerta.alerta_id}: relé ${alerta.id_rele} (comandado ${alerta.estado_comandado}, atual ${alerta.estado_atual})`;
  }

  if (!texto) return null;

  return (
    <div
      className="banner"
      role="alert"
      aria-live="assertive"
      onClick={() => {
        if (canFocus) focusAlerta(id);
        dispatch({ type: "DISMISS_BANNER" });
      }}
    >
      {texto}
    </div>
  );
}
