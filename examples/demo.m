%% ========================================================================
%  secure_estimation_demo.m
%
%  THREE DIFFERENT PROBLEMS, ONE SYSTEM.
%
%    P1  RESILIENCE      : compute d, hence q_max.  Depends ONLY on (A,C).
%                          Offline / design time.  No measurements involved.
%    P2  IDENTIFICATION  : which sensors are lying?  Depends on the DATA.
%                          Online.  Answer changes every run.
%    P3  RECONSTRUCTION  : what is x?  Depends on the DATA.  Online.
%
%  They are routinely conflated.  P1 tells you whether P2 and P3 are even
%  solvable; it never tells you the answer to either.  P3 is easier than P2:
%  a compromised sensor that happens to report the truth is invisible, so the
%  state can be exact while the attacked set is unknowable.
%
%  Each problem is solved three ways -- RANK-BASED, NULL-SPACE-BASED and
%  GRAPH-BASED -- so the three method families can be compared side by side.
%
%  Reference: H. Fawzi, P. Tabuada, S. Diggavi, "Secure estimation and control
%  for cyber-physical systems under adversarial attacks", IEEE TAC 59(6), 2014.
%
%  Base MATLAB only (no toolboxes).  Script with local functions: R2016b+.
%% ========================================================================

clear; clc;
tol = 1e-8;

%% ------------------------------------------------------------------------
%  The plant
%  ------------------------------------------------------------------------
%  Written in modal coordinates so the answer is verifiable by eye: with A
%  diagonal and eigenvalues of distinct magnitude, Fawzi et al. Lemma 1 says
%  d = min over eigenvectors v of |supp(Cv)|, and the eigenvectors are e_j,
%  so d = the smallest number of nonzeros in any COLUMN of C.

lam = [1.2; 0.8; -0.5; 2.0];        % distinct magnitudes  ->  Lemma 1 applies
A   = diag(lam);

%          mode1 mode2 mode3 mode4
C   = [      1     1     1     0        % sensor 1
             1     1     0     1        % sensor 2
             1     0     1     1        % sensor 3
             1     1     1     1        % sensor 4
             1     1     1     1        % sensor 5
             1     1     0     1        % sensor 6
             1     0     1     0        % sensor 7
             1     1     0     1  ];    % sensor 8

[p,n] = size(C);
T   = n;                            % Cayley-Hamilton: T > n buys nothing
Phi = obsBlocks(A,C,T);             % p-by-1 cell; Phi{i} is T-by-n

fprintf('plant: n = %d states, p = %d sensors, horizon T = n = %d\n',n,p,T);

%% ========================================================================
%  P1.  RESILIENCE -- d and q.   Offline.  Uses (A,C) only, never the data.
%  ========================================================================
fprintf('\n');
fprintf('========================================================\n');
fprintf(' PROBLEM 1   d and q_max      (property of (A,C) alone)\n');
fprintf('========================================================\n');

% ---- 1a. RANK-BASED: the algorithm in the paper -------------------------
%      Smallest |K| such that deleting the sensors OUTSIDE K leaves a
%      nontrivial kernel, i.e. such that the remaining sensors cannot
%      observe the state.  One rank test per subset, no information reused.
[d_rank, S_rank, work_rank] = d_by_rank(Phi,n,tol);

% ---- 1b. NULL-SPACE-BASED: carry the kernel down a search tree ----------
%      N_{G u {i}} = N_G n ker(O_i).  Kernels compose, ranks do not, so the
%      subspace is reused at every node and a branch dies the moment it
%      collapses to {0}.  Returns the witness z, not just a yes/no.
[d_null, S_null, z_null, work_null] = d_by_nullspace(Phi,n,tol);

% ---- 1c. GRAPH-BASED: the mode-sensor bipartite graph -------------------
%      Edge (mode j, sensor i) iff sensor i sees mode j, i.e. c_i v_j ~= 0.
%      By Lemma 1, d is the MINIMUM DEGREE on the mode side.  For a
%      non-derogatory A this turns the whole problem into counting.
[V,D]  = eig(A);
lamv   = diag(D);
Bip    = abs(C*V) > tol;            % p-by-n incidence matrix
deg    = sum(Bip,1);                % sensors per mode
[d_graph, jstar] = min(deg);
S_graph = find(Bip(:,jstar))';

fprintf('  1a rank-based enumeration   d = %d   critical sensors %s   (%d subsets)\n',...
        d_rank, mat2str(S_rank), work_rank);
fprintf('  1b null-space search        d = %d   critical sensors %s   (%d nodes)\n',...
        d_null, mat2str(S_null), work_null);
fprintf('  1c mode-sensor graph        d = %d   critical sensors %s   (min degree)\n',...
        d_graph, mat2str(S_graph));

d    = d_null;
qmax = floor((d-1)/2);              % = ceil(d/2 - 1), the paper's formula
fprintf('\n  d = %d  ->  q_max = %d\n', d, qmax);
fprintf('  regimes:  q <= %d correctable | %d <= q <= %d detectable only | q >= %d stealthy\n',...
        qmax, qmax+1, d-1, d);

fprintf('\n  mode-sensor incidence (rows = sensors, cols = modes):\n');
for i = 1:p
    fprintf('    sensor %d : %s\n', i, mat2str(double(Bip(i,:))));
end
fprintf('    degree   : %s   <- mode %d (lambda = %+.2f) is the weak one\n',...
        mat2str(deg), jstar, lamv(jstar));

fprintf('\n  NOTE: nothing above used a measurement.  d is a property of the\n');
fprintf('        sensor suite, fixed at design time.  It bounds what P2 and P3\n');
fprintf('        can achieve; it does not solve either of them.\n');

% the critical mode and its measurement signature -- used to build attacks
z  = V(:,jstar);  z = z/norm(z);
G  = zeros(p,T);
for i = 1:p, G(i,:) = (Phi{i}*z).'; end     % G(i,:) = what sensor i sees of z
supZ = find(any(abs(G) > tol, 2)).';

%% ========================================================================
%  P2 / P3, SCENARIO A:  q = 2 <= q_max.   Everything works.
%  ========================================================================
fprintf('\n');
fprintf('========================================================\n');
fprintf(' SCENARIO A   q = 2 <= q_max = %d\n', qmax);
fprintf('========================================================\n');

x_true   = [1; -2; 0.5; 3];
attacked = [2 6];
E        = zeros(p,T);
E(attacked,:) = [ 40 -15  7  22 ;
                 -60  31 -9  -3 ];        % arbitrary magnitude, that is the point
Y = measure(Phi,x_true,E);

% ---- DETECTION (cheapest question of all: needs only q < d) -------------
detected = residual(Phi,Y,1:p,tol) > tol;
fprintf('  detection (is any x consistent with all %d sensors?)  -> attack %s\n',...
        p, ternary(detected,'DETECTED','not detected'));

% ---- P2a  RANK-BASED identification ------------------------------------
%      Search supports by increasing size; accept K when the sensors outside
%      K are jointly consistent, i.e. rank([Phi_Kc  y_Kc]) == rank(Phi_Kc).
[Khat_rank, ties] = identify_by_rank(Phi,Y,tol);

% ---- P2b  NULL-SPACE-BASED identification: SYNDROME DECODING ------------
%      P spans the left null space of the stacked Phi, so P*Phi = 0 and
%           s = P*y = P*e
%      The syndrome depends ONLY on the attack -- the state is projected out.
%      Identification becomes: find the sparsest e explaining s.  This is
%      literally syndrome decoding of a real-valued code.
Pfull = cat(1,Phi{:});                       % (p*T)-by-n
Pnull = null(Pfull.').';                     % (p*T-n)-by-(p*T), rows span left null space
yv    = reshape(Y.',[],1);
ev    = reshape(E.',[],1);
synd  = Pnull*yv;
fprintf('  syndrome check ||P*y - P*e|| = %.2e   (state is projected out)\n',...
        norm(synd - Pnull*ev));
Khat_synd = identify_by_syndrome(Pnull,synd,T,p,tol);

% ---- P2c  GRAPH-BASED identification: the consistency graph -------------
%      Vertices = sensors, edge (i,j) iff some x explains both.  Honest
%      sensors are pairwise consistent, so they form a clique; the largest
%      jointly consistent clique is the honest set.  Pairwise consistency is
%      only NECESSARY, so every candidate clique is re-checked jointly.
[Adj, honest_graph] = consistency_graph(Phi,Y,tol);
Khat_graph = setdiff(1:p, honest_graph);

fprintf('  P2a rank-based subset search   attacked = %s\n', mat2str(Khat_rank));
fprintf('  P2b syndrome (null-space)      attacked = %s\n', mat2str(Khat_synd));
fprintf('  P2c consistency-graph clique   attacked = %s\n', mat2str(Khat_graph));
fprintf('      ground truth                        = %s\n', mat2str(attacked));
fprintf('      (%d support(s) of minimum size -- unique, so identification is sound)\n', ties);

% ---- P3  RECONSTRUCTION -------------------------------------------------
%      Once a support is fixed this is ordinary least squares on the healthy
%      rows.  It is well posed because |K| < d guarantees (A, C_Kc) observable.
x_hat = reconstruct(Phi,Y,setdiff(1:p,Khat_rank));
fprintf('  P3  state error ||x_hat - x|| = %.2e\n', norm(x_hat - x_true));

%% ========================================================================
%  SCENARIO B:  a compromised sensor that tells the truth is INVISIBLE.
%  ========================================================================
fprintf('\n');
fprintf('========================================================\n');
fprintf(' SCENARIO B   P3 is easier than P2\n');
fprintf('========================================================\n');

E2 = zeros(p,T);
E2(2,:) = [40 -15 7 22];        % sensor 2 lies
E2(6,:) = 0;                    % sensor 6 is compromised but reports honestly
Y2 = measure(Phi,x_true,E2);
Khat2 = identify_by_rank(Phi,Y2,tol);
x_hat2 = reconstruct(Phi,Y2,setdiff(1:p,Khat2));
fprintf('  compromised set = [2 6],  effective (lying) set = [2]\n');
fprintf('  P2 recovers %s  <- sensor 6 is unknowable, no method can find it\n', mat2str(Khat2));
fprintf('  P3 error    %.2e  <- the state is still exact\n', norm(x_hat2 - x_true));
fprintf('  => identification can only ever return the EFFECTIVE support.\n');

%% ========================================================================
%  SCENARIO C:  q = ceil(d/2).  Detection still works.  P2 and P3 fail, and
%               they fail SILENTLY -- the decoder returns a wrong state with
%               full confidence.
%  ========================================================================
qc = ceil(d/2);
fprintf('\n');
fprintf('========================================================\n');
fprintf(' SCENARIO C   q = %d = ceil(d/2) > q_max\n', qc);
fprintf('========================================================\n');

% Fawzi et al., proof of Proposition 2: split the critical support in half.
La = supZ(1:qc);                 % attacker corrupts these
Lb = supZ(qc+1:end);             % the "phantom" explanation lives here
fprintf('  critical support supp(Phi z) = %s   (|.| = d = %d)\n', mat2str(supZ), d);
fprintf('  attacker takes La = %s,  phantom half Lb = %s\n', mat2str(La), mat2str(Lb));

x_true_C = zeros(n,1);           % truth: state 0, sensors in La corrupted
E3 = zeros(p,T);
E3(La,:) = G(La,:);
Y3 = measure(Phi,x_true_C,E3);

% the same data is produced by state z with only |Lb| corrupted sensors
E3alt = zeros(p,T);  E3alt(Lb,:) = -G(Lb,:);
Y3alt = measure(Phi,z,E3alt);
fprintf('  two explanations give identical data:  ||Y_a - Y_b|| = %.2e\n', norm(Y3-Y3alt));
fprintf('    (x = 0, %d sensors attacked)   vs   (x = z, %d sensors attacked)\n',...
        numel(La), numel(Lb));

detected3 = residual(Phi,Y3,1:p,tol) > tol;
fprintf('  detection -> attack %s   (needs only q < d = %d)\n',...
        ternary(detected3,'DETECTED','not detected'), d);

[Khat3,ties3] = identify_by_rank(Phi,Y3,tol);
x_hat3 = reconstruct(Phi,Y3,setdiff(1:p,Khat3));
fprintf('  P2 returns attacked = %s   (truth was %s)          <-- WRONG\n',...
        mat2str(Khat3), mat2str(La));
fprintf('  P3 returns ||x_hat - x|| = %.2e  (truth was 0)   <-- WRONG, and silent\n',...
        norm(x_hat3 - x_true_C));
fprintf('  the l0 decoder prefers the %d-sparse story over the %d-sparse truth.\n',...
        numel(Lb), numel(La));
fprintf('  minimisers of that size: %d  -- the wrong answer is UNIQUE, so there is\n', ties3);
fprintf('  no tie to warn you.  Beyond q_max the estimator is confidently wrong.\n');

%% ========================================================================
%  SCENARIO D:  q = d.  Fully stealthy: even DETECTION fails.
%  ========================================================================
fprintf('\n');
fprintf('========================================================\n');
fprintf(' SCENARIO D   q = d = %d, perfectly undetectable\n', d);
fprintf('========================================================\n');

E4 = G;                               % corrupt every sensor in supp(Phi z)
Y4 = measure(Phi,x_true,E4);          % = Phi*(x_true + z), looks pristine
fprintf('  residual over all %d sensors = %.2e  -> attack NOT detected\n',...
        p, residual(Phi,Y4,1:p,tol));
x_hat4 = reconstruct(Phi,Y4,1:p);
fprintf('  estimator returns x + z; bias ||x_hat - x|| = %.3f along the critical mode\n',...
        norm(x_hat4 - x_true));
fprintf('  this is the security-index attack: cost d = %d sensors, zero trace.\n', d);

%% ========================================================================
%  Summary
%  ========================================================================
fprintf('\n');
fprintf('========================================================\n');
fprintf(' SUMMARY\n');
fprintf('========================================================\n');
fprintf('  problem            needs      offline/online   uses data\n');
fprintf('  detection          q < d      online           yes\n');
fprintf('  P3 reconstruction  q < d/2    online           yes\n');
fprintf('  P2 identification  q < d/2    online           yes (effective support only)\n');
fprintf('  P1 d and q_max     --         OFFLINE          no\n');
fprintf('\n  d = %d, q_max = %d, critical mode %d, critical sensors %s\n',...
        d, qmax, jstar, mat2str(supZ));

%% ========================================================================
%  Local functions
%  ========================================================================

function Phi = obsBlocks(A,C,T)
% Per-sensor observability blocks O_i = [c_i; c_i A; ...; c_i A^{T-1}].
% For production use, orthonormalise each block instead of forming powers.
    p = size(C,1); n = size(A,1);
    Phi = cell(p,1);
    for i = 1:p
        Oi = zeros(T,n); r = C(i,:);
        for k = 1:T
            Oi(k,:) = r;
            r = r*A;
        end
        Phi{i} = Oi;
    end
end

function Y = measure(Phi,x,E)
% Y(i,t) = (O_i x)_t + E(i,t)
    p = numel(Phi); T = size(Phi{1},1);
    Y = zeros(p,T);
    for i = 1:p, Y(i,:) = (Phi{i}*x).'; end
    Y = Y + E;
end

function r = residual(Phi,Y,S,tol)  %#ok<INUSD>
% Relative least-squares residual of the sensors in S: zero iff some single
% state x explains all of them exactly.  This one test underlies detection,
% identification and reconstruction alike.
    if isempty(S), r = 0; return; end
    M  = cat(1,Phi{S});
    yv = reshape(Y(S,:).',[],1);
    r  = norm(yv - M*(pinv(M)*yv)) / max(1,norm(yv));
end

function x = reconstruct(Phi,Y,S)
% P3: least squares on the sensors believed healthy.
    M  = cat(1,Phi{S});
    yv = reshape(Y(S,:).',[],1);
    x  = pinv(M)*yv;
end

% ---------------- P1: three ways to get d --------------------------------

function [d,Sbest,work] = d_by_rank(Phi,n,tol)
% RANK-BASED.  Sweep |K| = 0,1,2,...; K works when the sensors outside K
% have a nontrivial joint kernel, i.e. cannot observe the state.
% Cost: sum_{k<=d} nchoosek(p,k) rank tests, nothing reused between them.
    p = numel(Phi); work = 0;
    for k = 0:p
        Ks = subsetsOfSize(p,k);
        for r = 1:size(Ks,1)
            work = work + 1;
            keep = setdiff(1:p, Ks(r,:));
            if isempty(keep)
                d = k; Sbest = Ks(r,:); return
            end
            M = cat(1,Phi{keep});
            if rank(M,tol) < n
                d = k; Sbest = Ks(r,:); return
            end
        end
    end
    d = p; Sbest = 1:p;
end

function [d,Sbest,zbest,nodes] = d_by_nullspace(Phi,n,tol)
% NULL-SPACE-BASED.  Depth-first over sensors carrying the running kernel:
%   branch 1  sensor i is blind to the mode   -> intersect, prune if {0}
%   branch 2  sensor i sees it                -> cost + 1
% plus a bound on the best value found and a closed form once the surviving
% subspace is one dimensional.  Returns the witness z as a by-product.
    p = numel(Phi);
    best = struct('d',p+1,'z',[]); nodes = 0;
    rec(1, eye(n), 0);
    d = best.d; zbest = best.z; Sbest = supportOf(Phi,zbest,tol);

    function rec(i,B,cost)
        nodes = nodes + 1;
        if cost >= best.d, return, end
        if size(B,2) == 1
            visit(B(:,1)); return
        end
        if i > p
            for c = 1:size(B,2), visit(B(:,c)); end
            return
        end
        Bi = intersectKernel(B,Phi{i},tol);
        if size(Bi,2) > 0, rec(i+1,Bi,cost); end
        rec(i+1,B,cost+1);
    end

    function visit(v)
        k = numel(supportOf(Phi,v,tol));
        if k < best.d, best.d = k; best.z = v; end
    end
end

function B2 = intersectKernel(B,R,tol)  %#ok<INUSD>
% Orthonormal basis of span(B) n ker(R).  B has orthonormal columns, so B*Z
% with Z orthonormal is orthonormal again -- the representation is stable all
% the way down the tree.
    if isempty(R) || size(B,2) == 0, B2 = B; return, end
    B2 = B*null(R*B);
end

function S = supportOf(Phi,v,tol)
% supp(Phi v) = the sensors that see the direction v.
    p = numel(Phi); S = [];
    v = v/norm(v);
    for i = 1:p
        if norm(Phi{i}*v) > tol, S(end+1) = i; end %#ok<AGROW>
    end
end

% ---------------- P2: three ways to find the attacked set ----------------

function [Khat,ties] = identify_by_rank(Phi,Y,tol)
% RANK-BASED.  Smallest K such that the sensors outside K are jointly
% consistent with a single state.  ties = how many minimisers there are;
% ties > 1 means the attacked set is genuinely NOT identifiable from this data.
    p = numel(Phi);
    for k = 0:p
        Ks = subsetsOfSize(p,k); hits = [];
        for r = 1:size(Ks,1)
            keep = setdiff(1:p, Ks(r,:));
            if residual(Phi,Y,keep,tol) <= tol, hits(end+1) = r; end %#ok<AGROW>
        end
        if ~isempty(hits)
            Khat = Ks(hits(1),:); ties = numel(hits); return
        end
    end
    Khat = 1:p; ties = 1;
end

function Khat = identify_by_syndrome(Pnull,synd,T,p,tol)
% NULL-SPACE-BASED.  s = P*y = P*e contains no trace of the state, so this is
% syndrome decoding: find the sparsest block-sparse e with P*e = s.  Searching
% supports is the same combinatorics as above, but the unknown is now the
% attack rather than the state, and the problem is a pure sparse-recovery one
% -- which is what lets l1 / block-l1 relaxations and SMT solvers take over.
    for k = 0:p
        Ks = subsetsOfSize(p,k);
        for r = 1:size(Ks,1)
            K = Ks(r,:);
            cols = [];
            for i = K, cols = [cols, (i-1)*T+1 : i*T]; end %#ok<AGROW>
            Pk = Pnull(:,cols);
            if isempty(Pk)
                if norm(synd) <= tol, Khat = K; return, end
            elseif norm(synd - Pk*(pinv(Pk)*synd)) <= tol*max(1,norm(synd))
                Khat = K; return
            end
        end
    end
    Khat = 1:p;
end

function [Adj,honest] = consistency_graph(Phi,Y,tol)
% GRAPH-BASED.  Edge (i,j) iff some state explains sensors i and j together.
% Honest sensors are pairwise consistent, hence form a clique.  Pairwise
% consistency is necessary but NOT sufficient, so each candidate clique is
% verified jointly before being accepted.
    p = numel(Phi);
    Adj = false(p);
    for i = 1:p
        for j = i+1:p
            ok = residual(Phi,Y,[i j],tol) <= tol;
            Adj(i,j) = ok; Adj(j,i) = ok;
        end
    end
    honest = []; bestSize = -1;
    for mask = 0:2^p-1
        S = find(bitget(mask,1:p));
        if numel(S) <= bestSize, continue, end
        if ~isClique(Adj,S), continue, end
        if residual(Phi,Y,S,tol) <= tol
            honest = S; bestSize = numel(S);
        end
    end
end

function tf = isClique(Adj,S)
    tf = true;
    for a = 1:numel(S)
        for b = a+1:numel(S)
            if ~Adj(S(a),S(b)), tf = false; return, end
        end
    end
end

% ---------------- small helpers ------------------------------------------

function Ks = subsetsOfSize(p,k)
    if k == 0, Ks = zeros(1,0); else, Ks = nchoosek(1:p,k); end
end

function s = ternary(c,a,b)
    if c, s = a; else, s = b; end
end
