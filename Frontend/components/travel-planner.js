'use client';
import { AppHeader, DestinationChoices, Hero, HowItWorks } from './landing';
import TripBriefForm from './trip-brief-form';
import PlanResults from './plan-results';
import PlanComparison from './plan-comparison';
import { TripScope, useTrip } from './trip-provider';
export default function TravelPlanner() { return <TripScope><PlannerContent /></TripScope>; }
function PlannerContent() {
  const { draft, destinations, catalogStatus, catalogError, errors, requestError, phase, slow,
    plan, stale, announcement, errorRef, headingRef, retryCatalog, change, selectDestination, submit, cancelRequest } = useTrip();
  return <div className="shell"><a className="skip" href="#planner">Skip to trip planner</a><AppHeader />
    <main id="main"><Hero /><TripBriefForm draft={draft} destinations={destinations} catalogStatus={catalogStatus} catalogError={catalogError} onRetry={retryCatalog} onChange={change} onSubmit={submit} busy={phase === 'pending'} slow={slow} onCancel={() => cancelRequest()} errors={errors} errorRef={errorRef} />
      <p className={phase === 'pending' ? 'message' : 'screen-reader'} role="status" aria-live="polite">{announcement}</p>
      {requestError && <div className="request-error message error" role="alert"><h3>We could not finish this plan.</h3><p>{requestError}</p><a className="link-button" href="#planner">Return to your trip details ↑</a></div>}
      <DestinationChoices destinations={destinations} selected={draft.destination} onSelect={selectDestination} status={catalogStatus} onRetry={retryCatalog} />
      <PlanComparison />
      {plan && <PlanResults plan={plan} stale={stale} headingRef={headingRef} />}<HowItWorks />
    </main><footer className="footer"><strong>roamify · Open Horizons</strong><span>Hunza · Skardu · Murree · Swat · Lahore</span><span>FYP prototype · Sample data · No live bookings</span></footer>
  </div>;
}
