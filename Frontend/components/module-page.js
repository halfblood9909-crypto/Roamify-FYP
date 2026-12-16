'use client';
import ModuleFrame from './module-frame';
import { PlannerView, AccommodationView, TransportationView, ActivitiesView, CostView, PaymentsView, InvoicingView } from './module-views';
import WeatherPage from './weather-page';
const views = { planner: PlannerView, accommodation: AccommodationView, transportation: TransportationView, activities: ActivitiesView, weather: WeatherPage, cost: CostView, payments: PaymentsView, invoicing: InvoicingView };
export default function ModulePage({ kind }) {
  const View = views[kind];
  return <ModuleFrame kind={kind}><View /></ModuleFrame>;
}
