import Link from 'next/link';
export function QuoteReviewLink({resultSetId,tier}){return resultSetId&&tier?<p><Link className="secondary" href={'/booking-requests?plan='+encodeURIComponent(resultSetId)+'&tier='+encodeURIComponent(tier)}>Review quote for a manual booking request ↗</Link></p>:null;}
