import { AlertsPanel } from "@/components/AlertsPanel";
import { Banner } from "@/components/Banner";
import { IntegracaoPanels } from "@/components/IntegracaoPanels";
import { MapView } from "@/components/MapView";
import { OscillationsPanel } from "@/components/OscillationsPanel";
import { OutrosModulos } from "@/components/OutrosModulos";
import { SoePanel } from "@/components/SoePanel";
import { StatusBar } from "@/components/StatusBar";
import { StoreProvider } from "@/state/store";

export default function App() {
  return (
    <StoreProvider>
      <div className="app">
        <StatusBar />
        <div className="main">
          <div className="map-column">
            <Banner />
            <MapView />
          </div>
          <aside className="side">
            <IntegracaoPanels />
            <AlertsPanel />
            <OscillationsPanel />
            <SoePanel />
          </aside>
        </div>
        <OutrosModulos />
      </div>
    </StoreProvider>
  );
}
