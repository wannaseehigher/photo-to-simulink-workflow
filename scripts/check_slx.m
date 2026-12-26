function result = check_slx(model)
% CHECK_SLX — .slx 交付前自动检查（photo-to-simulink-workflow 阶段3.5/5 验收专用）
%
% 用法:
%   result = check_slx('myModel')    % 模型已加载或按名加载
%   result = check_slx('D:\path\to\model.slx')  % 也可传 .slx 文件路径
%
% 检查 4 项（2026-12-26 分级修订）:
%   1. 悬空线      — 有起点无终点（或反之）的连线           [闸门项]
%   2. 未连接端口  — 模块上没有任何线连接的端口              [闸门项]
%   3. 模块重叠    — 同一层级内模块包围盒相交（MAB 禁止重叠） [闸门项]
%   4. 连线交叉    — 同层线段相交（分支共享端点不算）        [advisory 提示项]
%      连线交叉属排版美观问题, 不代表结构错误; 大规模串联+反馈拓扑自动布局
%      常有固有交叉(实测 238 块模型原图/复现同为 10 处), 不阻塞交付。
%
% 返回结构体 result:
%   .dangling   — 悬空线 cell 列表 {lineFullName, whichEnd}
%   .unconnected — 未连接端口 cell 列表 {blockFullName, portType, portIndex}
%   .overlap    — 重叠模块对 cell 列表 {blockA, blockB}
%   .crossings  — 交叉线对 cell 列表 {lineA, lineB}
%   .pass       — 逻辑值, 三项闸门(悬空/未连接/重叠)全部通过为 true
%   .advisory   — 逻辑值, 无任何提示(含交叉)为 true
%
% 同时向命令行打印可读报告。本脚本只读模型, 不做任何修改。

    % ---------- 解析输入 ----------
    if ischar(model) || isstring(model)
        model = char(model);
        if endsWith(lower(model), '.slx') && contains(model, filesep) || endsWith(lower(model), '.slx')
            [~, base] = fileparts(model);
            if ~bdIsLoaded(base)
                load_system(model);
            end
            model = base;
        end
        if ~bdIsLoaded(model)
            load_system(model);
        end
    end

    dangling = {};
    unconnected = {};
    overlap = {};
    crossings = {};

    % ---------- 1 & 2: 全模型遍历（含子系统内部） ----------
    % 注意: find_system 的选项(LookUnderMasks/FollowLinks/SearchDepth/FindAll)
    % 必须全部出现在参数名值对之前, 否则会被当成搜索条件导致匹配为空。
    lines = find_system(model, 'FindAll', 'on', 'LookUnderMasks', 'all', ...
                        'FollowLinks', 'on', 'Type', 'line');
    for k = 1:numel(lines)
        lh = lines(k);
        src = get_param(lh, 'SrcPortHandle');
        dst = get_param(lh, 'DstPortHandle');
        % 线名用 "源端口 -> 终点端口", 分支线(同名源)也能相互区分
        if src == -1
            srcName = '<unconnected>';
        else
            try
                srcName = getfullname(src);
            catch
                srcName = '<unknown-src>';
            end
        end
        if isempty(dst) || all(dst == -1)
            dstName = '<unconnected>';
        else
            try
                dstName = getfullname(dst(1));  % 分支线取第一个终点
            catch
                dstName = '<unknown-dst>';
            end
        end
        srcName = regexprep(srcName, '/$', '');
        dstName = regexprep(dstName, '/$', '');
        name = sprintf('%s -> %s', srcName, dstName);
        if src == -1
            dangling(end+1, :) = {name, '无起点(Source)'}; %#ok<SAGROW>
        end
        if isempty(dst) || all(dst == -1)
            dangling(end+1, :) = {name, '无终点(Destination)'}; %#ok<SAGROW>
        end
    end

    % 注意: find_system 不带 'FindAll','on' 时返回"完整路径字符串的 cell 数组",
    % 带 'FindAll','on' 时返回句柄向量。下方 blocks 是路径 cell, lines 是句柄向量。
    blocks = find_system(model, 'LookUnderMasks', 'all', 'FollowLinks', 'on', ...
                         'Type', 'Block');
    for k = 1:numel(blocks)
        bh = blocks{k};  % 完整路径字符串
        % 跳过注释等无法按模块处理的对象
        try
            if strcmp(get_param(bh, 'BlockType'), 'Annotation')
                continue;
            end
        catch
            continue;
        end
        ph = [];
        try
            ph = get_param(bh, 'PortHandles');
        catch
            continue;  % 特殊对象无 PortHandles
        end
        portMap = {ph.Inport, '输入'; ph.Outport, '输出'; ph.LConn, 'LConn'; ph.RConn, 'RConn'};
        for p = 1:size(portMap, 1)
            ports = portMap{p, 1};
            for j = 1:numel(ports)
                if get_param(ports(j), 'Line') == -1
                    unconnected(end+1, :) = {char(bh), portMap{p, 2}, j}; %#ok<SAGROW>
                end
            end
        end
    end

    % ---------- 3 & 4: 按层级检查重叠与交叉 ----------
    % 收集所有含子模块的系统层级
    parentSet = containers.Map('KeyType', 'char', 'ValueType', 'any');
    for k = 1:numel(blocks)
        parentSet(char(get_param(blocks{k}, 'Parent'))) = true;
    end
    sysNames = parentSet.keys;
    for s = 1:numel(sysNames)
        sys = sysNames{s};
        sib = find_system(sys, 'SearchDepth', 1, 'LookUnderMasks', 'all', ...
                          'FollowLinks', 'on', 'Type', 'Block');
        sib(strcmp(sib, sys)) = [];  % 去掉系统本身
        % 3. 包围盒重叠
        posList = cell(1, numel(sib));
        for k = 1:numel(sib)
            try
                posList{k} = get_param(sib{k}, 'Position');
            catch
                posList{k} = [];
            end
        end
        for a = 1:numel(sib)
            if isempty(posList{a}), continue; end
            for b = a+1:numel(sib)
                if isempty(posList{b}), continue; end
                pa = posList{a}; pb = posList{b};
                if pa(1) < pb(3) && pb(1) < pa(3) && pa(2) < pb(4) && pb(2) < pa(4)
                    overlap(end+1, :) = {sib{a}, sib{b}}; %#ok<SAGROW>
                end
            end
        end
        % 4. 连线交叉（同层）
        slines = find_system(sys, 'SearchDepth', 1, 'FindAll', 'on', ...
                             'LookUnderMasks', 'all', 'Type', 'line');
        ptsList = cell(1, numel(slines));
        nmList = cell(1, numel(slines));
        for k = 1:numel(slines)
            try
                ptsList{k} = get_param(slines(k), 'Points');
                slh = slines(k);
                try
                    snm = getfullname(get_param(slh, 'SrcPortHandle'));
                catch
                    snm = '<unconnected>';
                end
                dph = get_param(slh, 'DstPortHandle');
                if isempty(dph) || all(dph == -1)
                    dnm = '<unconnected>';
                else
                    dnm = getfullname(dph(1));
                end
                nmList{k} = sprintf('%s -> %s', regexprep(snm, '/$', ''), regexprep(dnm, '/$', ''));
            catch
                ptsList{k} = []; nmList{k} = '';
            end
        end
        for a = 1:numel(slines)
            if isempty(ptsList{a}), continue; end
            for b = a+1:numel(slines)
                if isempty(ptsList{b}), continue; end
                if segLinesCross(ptsList{a}, ptsList{b})
                    crossings(end+1, :) = {nmList{a}, nmList{b}}; %#ok<SAGROW>
                end
            end
        end
    end

    % ---------- 报告 ----------
    nGate = size(dangling,1) + size(unconnected,1) + size(overlap,1);
    nCross = size(crossings,1);
    fprintf('\n===== check_slx 报告: %s =====\n', model);
    fprintf('1) 悬空线: %d 处\n', size(dangling,1));
    for k = 1:size(dangling,1)
        fprintf('   - %s (%s)\n', dangling{k,1}, dangling{k,2});
    end
    fprintf('2) 未连接端口: %d 处\n', size(unconnected,1));
    for k = 1:size(unconnected,1)
        fprintf('   - %s  %s 端口 #%d\n', unconnected{k,1}, unconnected{k,2}, unconnected{k,3});
    end
    fprintf('3) 模块重叠: %d 对\n', size(overlap,1));
    for k = 1:size(overlap,1)
        fprintf('   - %s  <->  %s\n', overlap{k,1}, overlap{k,2});
    end
    fprintf('4) 连线交叉(advisory, 不阻塞交付): %d 对\n', nCross);
    for k = 1:nCross
        fprintf('   - %s  ×  %s\n', crossings{k,1}, crossings{k,2});
    end
    if nGate == 0
        fprintf('结论: PASS —— 3 项闸门(悬空/未连接/重叠)全部通过');
        if nCross > 0
            fprintf(', 另有 %d 处交叉建议排版优化\n', nCross);
        else
            fprintf('\n');
        end
    else
        fprintf('结论: FAIL —— 闸门共 %d 处结构问题, 修复后重跑\n', nGate);
    end
    fprintf('=====================================\n\n');

    result = struct('dangling', {dangling}, 'unconnected', {unconnected}, ...
                    'overlap', {overlap}, 'crossings', {crossings}, ...
                    'pass', (nGate == 0), 'advisory', (nGate + nCross == 0));
end

function tf = segLinesCross(PA, PB)
% 判断两条折线(不同 line)是否存在"真交叉": 线段严格相交, 且交点
% 不是两折线共享的端点(分支/汇合不算交叉)。
    tf = false;
    tol = 1e-6;
    for i = 1:size(PA,1)-1
        A1 = PA(i,:); A2 = PA(i+1,:);
        for j = 1:size(PB,1)-1
            B1 = PB(j,:); B2 = PB(j+1,:);
            [hit, px, py] = segInt(A1, A2, B1, B2);
            if ~hit, continue; end
            % 交点与任一共享端点重合则跳过（分支连接在同一坐标）
            shared = false;
            endsA = [PA(1,:); PA(end,:)];
            endsB = [PB(1,:); PB(end,:)];
            for e1 = 1:2
                for e2 = 1:2
                    if norm(endsA(e1,:) - endsB(e2,:)) < 1e-6
                        shared = true;
                    end
                end
            end
            % 交点若恰在任一线段端点上且不与折线首尾重合, 保守起见:
            % 端点接触视为非交叉（避免 T 形误报, 由悬空线检查兜底）
            if ~shared
                onEnds = false;
                allEnds = [endsA; endsB];
                for e = 1:4
                    if norm(allEnds(e,:) - [px py]) < tol
                        onEnds = true;
                    end
                end
                if ~onEnds
                    tf = true;
                    return;
                end
            end
        end
    end
end

function [hit, px, py] = segInt(A1, A2, B1, B2)
% 两条线段严格相交判定（参数法, 平行/共线返回 false）
    hit = false; px = 0; py = 0;
    d1 = A2 - A1; d2 = B2 - B1;
    denom = d1(1)*d2(2) - d1(2)*d2(1);
    if abs(denom) < 1e-12
        return;  % 平行或共线
    end
    t = ((B1(1)-A1(1))*d2(2) - (B1(2)-A1(2))*d2(1)) / denom;
    u = ((B1(1)-A1(1))*d1(2) - (B1(2)-A1(2))*d1(1)) / denom;
    if t > 1e-9 && t < 1-1e-9 && u > 1e-9 && u < 1-1e-9
        hit = true;
        px = A1(1) + t*d1(1);
        py = A1(2) + t*d1(2);
    end
end
