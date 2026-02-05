import numpy as np
import pandas as pd
import itertools
from itertools import repeat
from ortools.linear_solver import pywraplp



# Optimization-based dispatch using OR-Tools
def ortools_dispatch(active_passenger, empty_vehicle, cost_matrix):
    
    # Assign larger set as A, smaller as B for optimization
    if len(active_passenger) >= len(empty_vehicle):
        A = active_passenger
        B = empty_vehicle
    else: 
        A = empty_vehicle
        B = active_passenger

    A_cnt = len(A)
    B_cnt = len(B)
    
    # Create MIP solver with SCIP backend
    solver = pywraplp.Solver.CreateSolver('SCIP')

    # Generate index arrays for optimization variables
    A_idx = sorted(list(itertools.chain(*list(repeat(list(range(A_cnt)), B_cnt)))))
    B_idx = list(itertools.chain(*list(repeat(list(range(B_cnt)), A_cnt))))

    # Create binary decision variables x[i, j]
    x = {}
    for t, p in zip(A_idx, B_idx):
        x[t, p] = solver.IntVar(0, 1, '')

    # Constraint: Each worker assigned to at most 1 task
    for i in range(A_cnt):
        solver.Add(solver.Sum([x[i, j] for j in range(B_cnt)]) <= 1)

    # Constraint: Each task assigned to exactly one worker
    for j in range(B_cnt):
        solver.Add(solver.Sum([x[i, j] for i in range(A_cnt)]) == 1)
    
    # Create objective function (minimize total cost)
    objective_terms = []
    for i in range(A_cnt):
        for j in range(B_cnt):
            objective_terms.append(cost_matrix[i][j] * x[i, j])

    solver.Minimize(solver.Sum(objective_terms))
    
    # Solve optimization problem
    status = solver.Solve()
    
    # Extract solution
    A_iloc = []
    B_iloc = []

    if status == pywraplp.Solver.OPTIMAL or status == pywraplp.Solver.FEASIBLE:
        for i in range(A_cnt):
            for j in range(B_cnt):
                if x[i, j].solution_value() > 0.5:
                    A_iloc.append(i) 
                    B_iloc.append(j)
    
    # Calculate matched distances
    iloc_distance = [cost_matrix[iloc_1, iloc_2] for iloc_1, iloc_2 in zip(A_iloc, B_iloc)]
    
    # Return results in correct order
    if len(active_passenger) >= len(empty_vehicle):
        dispatch_inf = {'vehicle': B_iloc, 'passenger': A_iloc, 'distance': iloc_distance}
    else:
        dispatch_inf = {'vehicle': A_iloc, 'passenger': B_iloc, 'distance': iloc_distance}    
    
    return dispatch_inf


# Sequential first-come-first-served dispatch using pre-computed cost matrix
def in_order_dispatch(active_passengers, empty_vehicles, cost_matrix):
    """Greedy first-come-first-served dispatch using pre-computed cost matrix.

    Cost matrix orientation: larger set is rows, smaller set is columns.
    """
    n_passengers = len(active_passengers)
    n_vehicles = len(empty_vehicles)

    vehicle_iloc = []
    passenger_iloc = []
    iloc_distance = []
    used_vehicles = set()

    for p_idx in range(n_passengers):
        if len(used_vehicles) >= n_vehicles:
            break

        # Get costs for this passenger to all vehicles
        if n_passengers >= n_vehicles:
            # cost_matrix shape: (n_passengers, n_vehicles)
            costs = cost_matrix[p_idx].copy()
        else:
            # cost_matrix shape: (n_vehicles, n_passengers)
            costs = cost_matrix[:, p_idx].copy()

        # Mask out already-assigned vehicles
        for v in used_vehicles:
            costs[v] = float('inf')

        best_v = int(np.argmin(costs))

        used_vehicles.add(best_v)
        vehicle_iloc.append(best_v)
        passenger_iloc.append(p_idx)
        iloc_distance.append(float(costs[best_v]))

    return {'vehicle': vehicle_iloc, 'passenger': passenger_iloc, 'distance': iloc_distance}