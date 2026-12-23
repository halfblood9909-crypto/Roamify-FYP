export function planHunza(data, people, budget, calendar, forecast) {
  if (!Number.isInteger(people) || people < 1 || people > 20 ||
      !Number.isInteger(budget) || budget < 1 || budget > 10000000 ||
      !data.schedules[calendar.length-1]) throw new RangeError('Invalid demo input');
  const nights=calendar.length-1;
  const schedule=data.schedules[nights].map(k=>typeof k==='number'?data.days[k]:data[k]);
  const weather = calendar.map(date=>{
    const day=forecast?.days.find(d=>d.date===date);
    return {...day,date,name:day?.condition??'Forecast unavailable',indoor:![0,1,2,3].includes(day?.code)};
  });
  const rooms = Math.ceil(people / data.roomCapacity);
  const plans = data.tiers.map((tier, index) => {
    const units = Math.ceil(people / tier.capacity);
    const days = schedule.map((day,i) => {
      const setting = weather[i].indoor ? 'indoor' : 'outdoor';
      const [activity,rate] = day[setting][index];
      return {route:day.route, activity, price:rate*people, weather:weather[i],
        setting:!day.indoorAlternatives ? 'Travel' : setting==='indoor' ? 'Indoor' : 'Outdoor'};
    });
    const costs = {
      Hotel: rooms*nights*tier.nightly,
      'Return transport': units*tier.returnRate,
      'Local transfers': Math.ceil(people/3)*tier.localPerGroup,
      Meals: people*days.length*tier.mealsPerPersonDay,
      Activities: days.reduce((sum,day)=>sum+day.price,0)
    };
    const total=Object.values(costs).reduce((sum,n)=>sum+n,0);
    return {...tier,units,rooms,days,costs,total,balance:budget-total};
  });
  return {plans, recommended:plans.filter(p=>p.balance>=0).at(-1)?.name};
}
