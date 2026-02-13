"use client";

import { useQuery } from "@tanstack/react-query";
import api from "@/lib/api";
import { 
  BarChart, 
  Bar, 
  XAxis, 
  YAxis, 
  CartesianGrid, 
  Tooltip, 
  Legend, 
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  LineChart,
  Line
} from "recharts";
import { Skeleton } from "@/components/ui/skeleton";

const COLORS = ['#4f46e5', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6'];

export default function AdminStatsPage() {
  const { data: stats, isLoading } = useQuery({
    queryKey: ["admin-stats"],
    queryFn: async () => {
        // In a real scenario, this would be a dedicated aggregation endpoint
        // For now, we simulate diverse data or fetch from summary if available
        // Mocking complex data for demonstration of "rich graphs"
        return {
            volume_by_day: [
                { name: 'Mon', conversations: 40, bookings: 24 },
                { name: 'Tue', conversations: 30, bookings: 13 },
                { name: 'Wed', conversations: 60, bookings: 45 },
                { name: 'Thu', conversations: 45, bookings: 28 },
                { name: 'Fri', conversations: 80, bookings: 60 },
                { name: 'Sat', conversations: 120, bookings: 95 },
                { name: 'Sun', conversations: 90, bookings: 75 },
            ],
            intent_distribution: [
                { name: 'Reservas', value: 450 },
                { name: 'Consultas Menú', value: 300 },
                { name: 'Horarios', value: 150 },
                { name: 'Reclamos', value: 50 },
                { name: 'Otros', value: 100 },
            ],
            agent_performance: [
                { name: 'RestaurantAgent', success_rate: 88, avg_time: 2.3 },
                { name: 'RAGAgent', success_rate: 92, avg_time: 1.5 },
                { name: 'SalesAgent', success_rate: 75, avg_time: 4.1 },
            ]
        };
    }
  });

  return (
    <div className="space-y-8">
      <h2 className="text-2xl font-bold text-white mb-6">Analítica Avanzada</h2>

      {/* Top Row: Volume & Intents */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        
        {/* Conversation Volume Trend */}
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
            <h3 className="text-lg font-semibold text-white mb-4">Volumen de Conversaciones vs Reservas</h3>
            <div className="h-[300px] w-full">
                {isLoading ? (
                    <Skeleton className="h-full w-full" />
                ) : (
                    <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={stats?.volume_by_day}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#27272a" vertical={false} />
                            <XAxis dataKey="name" stroke="#71717a" />
                            <YAxis stroke="#71717a" />
                            <Tooltip 
                                contentStyle={{ backgroundColor: '#18181b', borderColor: '#27272a', color: '#fff' }}
                            />
                            <Legend />
                            <Line type="monotone" dataKey="conversations" stroke="#4f46e5" strokeWidth={2} name="Conversaciones" />
                            <Line type="monotone" dataKey="bookings" stroke="#10b981" strokeWidth={2} name="Reservas Concretadas" />
                        </LineChart>
                    </ResponsiveContainer>
                )}
            </div>
        </div>

        {/* Intent Distribution */}
        <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
            <h3 className="text-lg font-semibold text-white mb-4">Distribución de Intenciones</h3>
            <div className="h-[300px] w-full">
                 {isLoading ? (
                    <Skeleton className="h-full w-full" />
                ) : (
                    <ResponsiveContainer width="100%" height="100%">
                        <PieChart>
                            <Pie
                                data={stats?.intent_distribution}
                                cx="50%"
                                cy="50%"
                                innerRadius={60}
                                outerRadius={100}
                                paddingAngle={5}
                                dataKey="value"
                            >
                                {stats?.intent_distribution?.map((entry: any, index: number) => (
                                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                                ))}
                            </Pie>
                            <Tooltip 
                                contentStyle={{ backgroundColor: '#18181b', borderColor: '#27272a', color: '#fff' }}
                            />
                            <Legend />
                        </PieChart>
                    </ResponsiveContainer>
                )}
            </div>
        </div>
      </div>

      {/* Bottom Row: Agent Performance */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-xl p-6">
         <h3 className="text-lg font-semibold text-white mb-4">Rendimiento por Agente</h3>
         <div className="h-[350px] w-full">
            {isLoading ? (
                <Skeleton className="h-full w-full" />
            ) : (
                <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stats?.agent_performance} layout="vertical" margin={{ left: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#27272a" horizontal={true} vertical={false} />
                        <XAxis type="number" stroke="#71717a" />
                        <YAxis type="category" dataKey="name" stroke="#e0e7ff" width={100} />
                        <Tooltip 
                            cursor={{ fill: '#27272a' }}
                            contentStyle={{ backgroundColor: '#18181b', borderColor: '#27272a', color: '#fff' }}
                        />
                        <Legend />
                        <Bar dataKey="success_rate" name="Tasa de Éxito (%)" fill="#4f46e5" radius={[0, 4, 4, 0]} />
                        <Bar dataKey="avg_time" name="Tiempo Promedio (min)" fill="#f59e0b" radius={[0, 4, 4, 0]} />
                    </BarChart>
                </ResponsiveContainer>
            )}
         </div>
      </div>
    </div>
  );
}
