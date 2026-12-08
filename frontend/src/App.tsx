import React from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { LanguageProvider } from "@/context/LanguageContext";
import { ThemeProvider } from "@/context/ThemeContext";
import { Layout } from "@/components/Layout";
import { OverviewPage } from "@/pages/OverviewPage";
import { MarketExplorerPage } from "@/pages/MarketExplorerPage";
import { PriceForecastPage } from "@/pages/PriceForecastPage";
import { BestMandiPage } from "@/pages/BestMandiPage";
import { SmartAdvisoryPage } from "@/pages/SmartAdvisoryPage";
import { CropStoragePage } from "@/pages/CropStoragePage";
import { WeatherArrivalsPage } from "@/pages/WeatherArrivalsPage";
import { DataSourcesReportsPage } from "@/pages/DataSourcesReportsPage";

export function AppRoutes() {
  return (
    <ThemeProvider>
      <LanguageProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<OverviewPage />} />
            <Route path="/explorer" element={<MarketExplorerPage />} />
            <Route path="/forecast" element={<PriceForecastPage />} />
            <Route path="/compare" element={<BestMandiPage />} />
            <Route path="/advisory" element={<SmartAdvisoryPage />} />
            <Route path="/crops" element={<CropStoragePage />} />
            <Route path="/weather" element={<WeatherArrivalsPage />} />
            <Route path="/reports" element={<DataSourcesReportsPage />} />
          </Routes>
        </Layout>
      </LanguageProvider>
    </ThemeProvider>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppRoutes />
    </BrowserRouter>
  );
}
