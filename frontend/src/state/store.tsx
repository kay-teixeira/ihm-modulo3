import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  type ReactNode,
} from "react";

import {
  initialState,
  listAlertas,
  listSoe,
  reducer,
  type AppAction,
  type AppState,
} from "@/state/reducer";
import {
  alertasOscilacaoPainel,
  alertasParaCamadaMapa,
  alertasRegionaisPainel,
} from "@/state/selectors";
import { SupervisorySocket, ackAlerta, fetchState } from "@/ws/client";

type StoreValue = {
  state: AppState;
  dispatch: React.Dispatch<AppAction>;
  alertasMapa: ReturnType<typeof alertasParaCamadaMapa>;
  regionais: ReturnType<typeof alertasRegionaisPainel>;
  oscilacoes: ReturnType<typeof alertasOscilacaoPainel>;
  soe: ReturnType<typeof listSoe>;
  acknowledge: (id: string) => Promise<void>;
  focusAlerta: (id: string | null) => void;
};

const StoreCtx = createContext<StoreValue | null>(null);

export function StoreProvider({ children }: { children: ReactNode }) {
  const [state, dispatch] = useReducer(reducer, initialState);
  const stateRef = useRef(state);
  stateRef.current = state;
  const resyncing = useRef(false);

  const resync = useCallback(async () => {
    if (resyncing.current) return;
    resyncing.current = true;
    try {
      const estado = await fetchState();
      dispatch({ type: "RESYNC_STATE", estado });
    } catch {
      // a próxima reconexão WS aplica snapshot
    } finally {
      resyncing.current = false;
      dispatch({ type: "CLEAR_RESYNC" });
    }
  }, []);

  useEffect(() => {
    const socket = new SupervisorySocket({
      dispatch,
      onNeedsResync: () => {
        void resync();
      },
      getClockOffset: () => stateRef.current.clockOffsetMs,
    });
    socket.connect();
    return () => socket.close();
  }, [resync]);

  useEffect(() => {
    if (state.needsResync) {
      void resync();
    }
  }, [state.needsResync, resync]);

  const value = useMemo<StoreValue>(() => {
    const alertas = listAlertas(state);
    return {
      state,
      dispatch,
      alertasMapa: alertasParaCamadaMapa(alertas, {
        exibirNormalizados: state.ui.exibirNormalizados,
      }),
      regionais: alertasRegionaisPainel(alertas, {
        exibirForaDeFoco: state.ui.exibirForaDeFoco,
      }),
      oscilacoes: alertasOscilacaoPainel(alertas, {
        exibirForaDeFoco: state.ui.exibirForaDeFoco,
        zonaFiltro: state.ui.zonaOscilacao,
      }),
      soe: listSoe(state),
      acknowledge: async (id: string) => {
        await ackAlerta(id);
      },
      focusAlerta: (id) =>
        dispatch({ type: "SET_UI", patch: { focusAlertaId: id } }),
    };
  }, [state]);

  return <StoreCtx.Provider value={value}>{children}</StoreCtx.Provider>;
}

export function useStore(): StoreValue {
  const ctx = useContext(StoreCtx);
  if (!ctx) throw new Error("useStore fora do StoreProvider");
  return ctx;
}
