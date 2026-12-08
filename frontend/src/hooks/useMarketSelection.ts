import { useEffect, useState } from "react";
import { api } from "@/services/api";
import type { MarketFilters } from "@/types/api";

export function useMarketSelection(defaultCrop = "Tomato", defaultMarket = "Kurnool", defaultState = "Andhra Pradesh") {
  const [filters, setFilters] = useState<MarketFilters | null>(null);
  const [stateName, setStateName] = useState(defaultState);
  const [crop, setCrop] = useState(defaultCrop);
  const [market, setMarket] = useState(defaultMarket);
  const [filtersError, setFiltersError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getFilters()
      .then((f) => {
        setFilters(f);
        if (f.states?.length && !f.states.includes(stateName)) {
          setStateName(f.states[0]);
        }
      })
      .catch((e) => setFiltersError(e.message));
  }, []);

  const stateMarkets =
    (stateName && filters?.state_markets?.[stateName]) ||
    filters?.markets || ["Kurnool", "Adoni", "Nandyal", "Madanapalle", "Pune", "Nashik"];

  const stateDistricts = (stateName && filters?.state_districts?.[stateName]) || filters?.districts || [];

  const availableCropsForMarket =
    (market && filters?.market_commodities?.[market]) ||
    filters?.commodities || ["Tomato", "Onion", "Groundnut", "Potato", "Dry Chilli", "Paddy"];

  const allCrops = filters?.commodities || availableCropsForMarket;

  function selectState(nextState: string) {
    setStateName(nextState);
    const mkts = filters?.state_markets?.[nextState] || [];
    if (mkts.length > 0) {
      const nextMkt = mkts.includes(market) ? market : mkts[0];
      setMarket(nextMkt);
      const validCrops = filters?.market_commodities?.[nextMkt] || [];
      if (validCrops.length > 0 && !validCrops.includes(crop)) {
        setCrop(validCrops[0]);
      }
    }
  }

  function selectMarket(nextMarket: string) {
    setMarket(nextMarket);
    const validCrops = filters?.market_commodities?.[nextMarket] || [];
    if (validCrops.length > 0 && !validCrops.includes(crop)) {
      setCrop(validCrops[0]);
    }
  }

  return {
    filters,
    filtersError,
    stateName,
    setStateName: selectState,
    market,
    setMarket: selectMarket,
    crop,
    setCrop,
    stateMarkets,
    stateDistricts,
    availableCropsForMarket,
    allCrops,
  };
}
