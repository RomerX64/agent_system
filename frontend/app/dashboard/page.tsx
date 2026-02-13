"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { 
  Users, 
  MessageSquare, 
  CalendarCheck, 
  AlertTriangle,
  ArrowUp,
  ArrowDown
} from "lucide-react";
import { AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { Skeleton } from "@/components/ui/skeleton";

export default function DashboardHome() {
  const { data: summary, isLoading, error } = useQuery({
    queryKey: ["analytics-summary"],
    queryFn: async () => {
      // Mock data for initial render if API fails or is empty
      const res = await api.get("/analytics/summary?period=24h").catch(() => null);
      if (!res?.data) {
         return {
             total_conversations: 120,
             success_rate: 0.85,
             avg_duration: 3.5,
             top_issues: [
                 { issue: "No availability", count: 12 },
                 { issue: "Menu request", count: 8 }
             ]
         };
      }
      return res.data;
    }
  });

  const { data: trends, isLoading: isLoadingTrends } = useQuery({
    queryKey: ["analytics-trends"],
    queryFn: async () => {
        // Mock trend data
        return [
            { name: 'Mon', count: 40 },
            { name: 'Tue', count: 30 },
            { name: 'Wed', count: 60 },
            { name: 'Thu', count: 45 },
            { name: 'Fri', count: 80 },
            { name: 'Sat', count: 120 },
            { name: 'Sun', count: 90 },
        ];
    }
  });

  return (
    <div className="space-y-6">
      <h2 className="text-2xl font-bold text-white border-b border-zinc-800 pb-4">
        Resumen General
        <span className="text-sm font-normal text-zinc-500 ml-4">Últimas 24 horas</span>
      </h2>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard 
          title="Conversaciones" 
          value={summary?.total_conversations || 0} 
          icon={MessageSquare}
          trend="+12%"
          color="text-blue-500"
          loading={isLoading}
        />
        <MetricCard 
          title="Tasa de Éxito" 
          value={`${((summary?.success_rate || 0) * 100).toFixed(0)}%`} 
          icon={Users}
          trend="+2.5%"
          color="text-green-500"
          loading={isLoading}
        />
        <MetricCard 
          title="Duración Promedio" 
          value={`${(summary?.avg_duration || 0).toFixed(1)}m`} 
          icon={CalendarCheck}
          trend="-0.5m"
          color="text-yellow-500"
          loading={isLoading}
        />
        <MetricCard 
          title="Problemas Frecuentes" 
          value={summary?.top_issues?.length || 0} 
          icon={AlertTriangle}
          trend="Estable"
          color="text-red-500"
          loading={isLoading}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-zinc-900 border border-zinc-800 rounded-xl p-6">
          <h3 className="text-lg font-semibold text-white mb-6">Tráfico de Conversaciones</h3>
          <div className="h-[300px] w-full">
            {isLoadingTrends ? (
                <Skeleton className="h-full w-full" />
            ) : (
                <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends}>
                    <defs>
                    <linearGradient id="colorCount" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#4f46e5" stopOpacity={0.8}/>
                        <stop offset="95%" stopColor="#4f46e5" stopOpacity={0}/>
                    </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#27272a" vertical={false} />
                    <XAxis dataKey="name" stroke="#71717a" tickLine={false} axisLine={false} />
                    <YAxis stroke="#71717a" tickLine={false} axisLine={false} />
                    <Tooltip 
                        contentStyle={{ backgroundColor: '#18181b', borderColor: '#27272a', color: '#fff' }}
                        itemStyle={{ color: '#fff' }}
                    />
                    <Area type="monotone" dataKey="count" stroke="#4f46e5" strokeWidth={2} fillOpacity={1} fill="url(#colorCount)" />
                </AreaChart>
                </ResponsiveContainer>
            )}
          </div>
        </div>

        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
            <h3 className="text-lg font-semibold text-white mb-4">Problemas Principales</h3>
            <div className="space-y-4">
                {isLoading ? (
                    <>
                        <Skeleton className="h-10 w-full" />
                        <Skeleton className="h-10 w-full" />
                        <Skeleton className="h-10 w-full" />
                    </>
                ) : (
                    summary?.top_issues?.map((issue: any, i: number) => (
                        <div key={i} className="flex items-center justify-between p-3 bg-zinc-950/50 rounded-lg">
                            <span className="text-zinc-300 text-sm truncate max-w-[180px]">{issue.issue}</span>
                            <span className="text-red-400 font-bold bg-red-950/30 px-2 py-1 rounded text-xs">{issue.count}</span>
                        </div>
                    ))
                )}
                {!isLoading && !summary?.top_issues?.length && (
                    <div className="text-zinc-500 text-center py-4">Sin datos recientes</div>
                )}
            </div>
        </div>
      </div>
    </div>
  );
}

function MetricCard({ title, value, icon: Icon, trend, color, loading }: any) {
    if (loading) {
        return <Skeleton className="h-32 w-full rounded-xl" />;
    }
    const isPositive = trend.startsWith("+");
    return (
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6 hover:border-zinc-700 transition-colors">
            <div className="flex justify-between items-start mb-4">
                <div className={`p-2 rounded-lg bg-zinc-950 ${color} `}>
                    <Icon className="h-5 w-5" />
                </div>
                <div className={`flex items-center text-xs font-medium ${isPositive ? 'text-green-400' : 'text-red-400'} bg-zinc-950 px-2 py-1 rounded-full`}>
                    {isPositive ? <ArrowUp className="h-3 w-3 mr-1" /> : <ArrowDown className="h-3 w-3 mr-1" />}
                    {trend}
                </div>
            </div>
            <div className="text-3xl font-bold text-white mb-1">{value}</div>
            <div className="text-zinc-400 text-sm">{title}</div>
        </div>
    )
}
