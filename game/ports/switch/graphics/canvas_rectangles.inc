// Generated local overrides: only default 1280/720 literals change.

REX_EXTERN(__restgprlr_26);
REX_EXTERN(__restgprlr_28);
REX_EXTERN(__savegprlr_26);
REX_EXTERN(__savegprlr_28);
REX_EXTERN(sub_8279CF88);
REX_EXTERN(sub_8279D3B0);
REX_EXTERN(sub_8279DD90);
REX_EXTERN(sub_8279DFD0);
REX_EXTERN(sub_82C4EA00);
REX_EXTERN(sub_82CC4258);
REX_EXTERN(sub_82E828A8);
REX_EXTERN(sub_82E828F0);
REX_EXTERN(sub_82E82D08);
REX_EXTERN(sub_82EFCAC0);
REX_EXTERN(sub_82F02D70);

extern "C" REX_FUNC(sub_82CD3328) {
	REX_FUNC_PROLOGUE();
	// lis r11,-31916
	ctx.r11.s64 = -2091646976;
	// addi r10,r11,8160
	ctx.r10.s64 = ctx.r11.s64 + 8160;
	// lwz r11,20(r10)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r10.u32 + 20);
	// lwz r10,20732(r10)
	ctx.r10.u64 = REX_LOAD_U32(ctx.r10.u32 + 20732);
	// cmpw cr6,r11,r10
	ctx.cr6.compare<int32_t>(ctx.r11.s32, ctx.r10.s32, ctx.xer);
	// bge cr6,0x82cd3344
	if (!ctx.cr6.lt) goto loc_82CD3344;
	// mr r11,r10
	ctx.r11.u64 = ctx.r10.u64;
loc_82CD3344:
	// addi r11,r11,-1
	ctx.r11.s64 = ctx.r11.s64 + -1;
	// cmplwi cr6,r11,3
	ctx.cr6.compare<uint32_t>(ctx.r11.u32, 3, ctx.xer);
	// bgt cr6,0x82cd33b4
	if (ctx.cr6.gt) goto loc_82CD33B4;
	// mtctr r11
	ctx.ctr.u64 = ctx.r11.u64;
	// cmpwi cr6,r11,0
	ctx.cr6.compare<int32_t>(ctx.r11.s32, 0, ctx.xer);
	// bdzf 4*cr6+eq,0x82cd3378
	--ctx.ctr.u64;
	if (ctx.ctr.u32 == 0 && !ctx.cr6.eq) goto loc_82CD3378;
	// bdzf 4*cr6+eq,0x82cd338c
	--ctx.ctr.u64;
	if (ctx.ctr.u32 == 0 && !ctx.cr6.eq) goto loc_82CD338C;
	// bne cr6,0x82cd33a0
	if (!ctx.cr6.eq) goto loc_82CD33A0;
	// li r11,1280
	ctx.r11.u64 = ufc3::gpu::video::Width();
	// li r10,720
	ctx.r10.u64 = ufc3::gpu::video::Height();
	// stw r11,804(r3)
	REX_STORE_U32(ctx.r3.u32 + 804, ctx.r11.u32);
	// stw r10,808(r3)
	REX_STORE_U32(ctx.r3.u32 + 808, ctx.r10.u32);
	// blr 
	return;
loc_82CD3378:
	// li r11,1024
	ctx.r11.s64 = 1024;
	// li r10,768
	ctx.r10.s64 = 768;
	// stw r11,804(r3)
	REX_STORE_U32(ctx.r3.u32 + 804, ctx.r11.u32);
	// stw r10,808(r3)
	REX_STORE_U32(ctx.r3.u32 + 808, ctx.r10.u32);
	// blr 
	return;
loc_82CD338C:
	// li r11,640
	ctx.r11.s64 = 640;
	// li r10,576
	ctx.r10.s64 = 576;
	// stw r11,804(r3)
	REX_STORE_U32(ctx.r3.u32 + 804, ctx.r11.u32);
	// stw r10,808(r3)
	REX_STORE_U32(ctx.r3.u32 + 808, ctx.r10.u32);
	// blr 
	return;
loc_82CD33A0:
	// li r11,640
	ctx.r11.s64 = 640;
	// li r10,480
	ctx.r10.s64 = 480;
	// stw r11,804(r3)
	REX_STORE_U32(ctx.r3.u32 + 804, ctx.r11.u32);
	// stw r10,808(r3)
	REX_STORE_U32(ctx.r3.u32 + 808, ctx.r10.u32);
	// blr 
	return;
loc_82CD33B4:
	// lis r11,-31940
	ctx.r11.s64 = -2093219840;
	// lwz r11,-26440(r11)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r11.u32 + -26440);
	// lwz r10,164(r11)
	ctx.r10.u64 = REX_LOAD_U32(ctx.r11.u32 + 164);
	// stw r10,804(r3)
	REX_STORE_U32(ctx.r3.u32 + 804, ctx.r10.u32);
	// lwz r9,168(r11)
	ctx.r9.u64 = REX_LOAD_U32(ctx.r11.u32 + 168);
	// stw r9,808(r3)
	REX_STORE_U32(ctx.r3.u32 + 808, ctx.r9.u32);
	// blr 
	return;
}

extern "C" REX_FUNC(sub_82E828F0) {
	REX_FUNC_PROLOGUE();
	uint32_t ea{};
	// mflr r12
	ctx.r12.u64 = ctx.lr;
	// bl 0x82efc908
	ctx.lr = 0x82E828F8;
	__savegprlr_28(ctx, base);
	// stwu r1,-128(r1)
	ea = -128 + ctx.r1.u32;
	REX_STORE_U32(ea, ctx.r1.u32);
	ctx.r1.u32 = ea;
	// mr r29,r3
	ctx.r29.u64 = ctx.r3.u64;
	// mr r28,r4
	ctx.r28.u64 = ctx.r4.u64;
	// bl 0x82e82d08
	ctx.lr = 0x82E82908;
	sub_82E82D08(ctx, base);
	// lis r11,3276
	ctx.r11.s64 = 214695936;
	// ori r10,r11,52428
	ctx.r10.u64 = ctx.r11.u64 | 52428;
	// lwz r31,36(r28)
	ctx.r31.u64 = REX_LOAD_U32(ctx.r28.u32 + 36);
	// cmplw cr6,r31,r10
	ctx.cr6.compare<uint32_t>(ctx.r31.u32, ctx.r10.u32, ctx.xer);
	// stw r31,52(r29)
	REX_STORE_U32(ctx.r29.u32 + 52, ctx.r31.u32);
	// bgt cr6,0x82e82930
	if (ctx.cr6.gt) goto loc_82E82930;
	// rlwinm r11,r31,2,0,29
	ctx.r11.u64 = __builtin_rotateleft64(ctx.r31.u32 | (ctx.r31.u64 << 32), 2) & 0xFFFFFFFC;
	// add r11,r31,r11
	ctx.r11.u64 = ctx.r31.u64 + ctx.r11.u64;
	// rlwinm r30,r11,2,0,29
	ctx.r30.u64 = __builtin_rotateleft64(ctx.r11.u32 | (ctx.r11.u64 << 32), 2) & 0xFFFFFFFC;
	// b 0x82e82934
	goto loc_82E82934;
loc_82E82930:
	// li r30,-1
	ctx.r30.s64 = -1;
loc_82E82934:
	// bl 0x8279d3b0
	ctx.lr = 0x82E82938;
	sub_8279D3B0(ctx, base);
	// cmpwi cr6,r3,0
	ctx.cr6.compare<int32_t>(ctx.r3.s32, 0, ctx.xer);
	// li r4,2
	ctx.r4.s64 = 2;
	// beq cr6,0x82e82950
	if (ctx.cr6.eq) goto loc_82E82950;
	// mr r3,r30
	ctx.r3.u64 = ctx.r30.u64;
	// bl 0x8279cf88
	ctx.lr = 0x82E8294C;
	sub_8279CF88(ctx, base);
	// b 0x82e8295c
	goto loc_82E8295C;
loc_82E82950:
	// addi r11,r30,15
	ctx.r11.s64 = ctx.r30.s64 + 15;
	// rlwinm r3,r11,28,4,31
	ctx.r3.u64 = __builtin_rotateleft64(ctx.r11.u32 | (ctx.r11.u64 << 32), 28) & 0xFFFFFFF;
	// bl 0x8279dd90
	ctx.lr = 0x82E8295C;
	sub_8279DD90(ctx, base);
loc_82E8295C:
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82e829a4
	if (ctx.cr6.eq) goto loc_82E829A4;
	// addic. r11,r31,-1
	ctx.xer.ca = ctx.r31.u32 > 0;
	ctx.r11.s64 = ctx.r31.s64 + -1;
	ctx.cr0.compare<int32_t>(ctx.r11.s32, 0, ctx.xer);
	// blt 0x82e8299c
	if (ctx.cr0.lt) goto loc_82E8299C;
	// addi r10,r11,1
	ctx.r10.s64 = ctx.r11.s64 + 1;
	// addi r11,r3,-4
	ctx.r11.s64 = ctx.r3.s64 + -4;
	// li r8,1280
	ctx.r8.u64 = ufc3::gpu::video::Width();
	// li r9,720
	ctx.r9.u64 = ufc3::gpu::video::Height();
	// mtctr r10
	ctx.ctr.u64 = ctx.r10.u64;
	// li r10,0
	ctx.r10.s64 = 0;
loc_82E82984:
	// stw r10,4(r11)
	REX_STORE_U32(ctx.r11.u32 + 4, ctx.r10.u32);
	// stw r10,8(r11)
	REX_STORE_U32(ctx.r11.u32 + 8, ctx.r10.u32);
	// stw r10,12(r11)
	REX_STORE_U32(ctx.r11.u32 + 12, ctx.r10.u32);
	// stw r8,16(r11)
	REX_STORE_U32(ctx.r11.u32 + 16, ctx.r8.u32);
	// stwu r9,20(r11)
	ea = 20 + ctx.r11.u32;
	REX_STORE_U32(ea, ctx.r9.u32);
	ctx.r11.u32 = ea;
	// bdnz 0x82e82984
	--ctx.ctr.u64;
	if (ctx.ctr.u32 != 0) goto loc_82E82984;
loc_82E8299C:
	// mr r31,r3
	ctx.r31.u64 = ctx.r3.u64;
	// b 0x82e829a8
	goto loc_82E829A8;
loc_82E829A4:
	// li r31,0
	ctx.r31.s64 = 0;
loc_82E829A8:
	// lwz r3,48(r29)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r29.u32 + 48);
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82e829bc
	if (ctx.cr6.eq) goto loc_82E829BC;
	// li r4,2
	ctx.r4.s64 = 2;
	// bl 0x8279dfd0
	ctx.lr = 0x82E829BC;
	sub_8279DFD0(ctx, base);
loc_82E829BC:
	// stw r31,48(r29)
	REX_STORE_U32(ctx.r29.u32 + 48, ctx.r31.u32);
	// rotlwi r3,r31,0
	ctx.r3.u64 = __builtin_rotateleft32(ctx.r31.u32, 0);
	// lwz r4,32(r28)
	ctx.r4.u64 = REX_LOAD_U32(ctx.r28.u32 + 32);
	// lwz r11,52(r29)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r29.u32 + 52);
	// rlwinm r10,r11,2,0,29
	ctx.r10.u64 = __builtin_rotateleft64(ctx.r11.u32 | (ctx.r11.u64 << 32), 2) & 0xFFFFFFFC;
	// add r11,r11,r10
	ctx.r11.u64 = ctx.r11.u64 + ctx.r10.u64;
	// rlwinm r5,r11,2,0,29
	ctx.r5.u64 = __builtin_rotateleft64(ctx.r11.u32 | (ctx.r11.u64 << 32), 2) & 0xFFFFFFFC;
	// bl 0x82efcac0
	ctx.lr = 0x82E829DC;
	sub_82EFCAC0(ctx, base);
	// addi r1,r1,128
	ctx.r1.s64 = ctx.r1.s64 + 128;
	// b 0x82efc958
	__restgprlr_28(ctx, base);
	return;
}

extern "C" REX_FUNC(sub_82CC4658) {
	REX_FUNC_PROLOGUE();
	PPCRegister temp{};
	uint32_t ea{};
	// mflr r12
	ctx.r12.u64 = ctx.lr;
	// bl 0x82efc900
	ctx.lr = 0x82CC4660;
	__savegprlr_26(ctx, base);
	// stwu r1,-176(r1)
	ea = -176 + ctx.r1.u32;
	REX_STORE_U32(ea, ctx.r1.u32);
	ctx.r1.u32 = ea;
	// lhz r11,16(r5)
	ctx.r11.u64 = REX_LOAD_U16(ctx.r5.u32 + 16);
	// mr r28,r3
	ctx.r28.u64 = ctx.r3.u64;
	// lhz r10,18(r5)
	ctx.r10.u64 = REX_LOAD_U16(ctx.r5.u32 + 18);
	// mr r29,r4
	ctx.r29.u64 = ctx.r4.u64;
	// extsh r9,r11
	ctx.r9.s64 = ctx.r11.s16;
	// li r4,95
	ctx.r4.s64 = 95;
	// srawi r8,r9,1
	ctx.xer.ca = (ctx.r9.s32 < 0) & ((ctx.r9.u32 & 0x1) != 0);
	ctx.r8.s64 = ctx.r9.s32 >> 1;
	// mr r3,r5
	ctx.r3.u64 = ctx.r5.u64;
	// extsh r27,r10
	ctx.r27.s64 = ctx.r10.s16;
	// addze r30,r8
	temp.s64 = ctx.r8.s64 + ctx.xer.ca;
	ctx.xer.ca = temp.u32 < ctx.r8.u32;
	ctx.r30.s64 = temp.s64;
	// bl 0x82f02d70
	ctx.lr = 0x82CC4690;
	sub_82F02D70(ctx, base);
	if (ctx.r30.u32 == 1280 && ctx.r27.u32 == 720) { ctx.r30.u64 = ufc3::gpu::video::Width(); ctx.r27.u64 = ufc3::gpu::video::Height(); }
	// lwz r7,0(r29)
	ctx.r7.u64 = REX_LOAD_U32(ctx.r29.u32 + 0);
	// lis r6,-32241
	ctx.r6.s64 = -2112946176;
	// lwz r5,4(r29)
	ctx.r5.u64 = REX_LOAD_U32(ctx.r29.u32 + 4);
	// li r31,0
	ctx.r31.s64 = 0;
	// lwz r11,8(r29)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r29.u32 + 8);
	// addi r10,r6,-17972
	ctx.r10.s64 = ctx.r6.s64 + -17972;
	// stb r31,96(r1)
	REX_STORE_U8(ctx.r1.u32 + 96, ctx.r31.u8);
	// addi r26,r3,1
	ctx.r26.s64 = ctx.r3.s64 + 1;
	// stw r10,92(r1)
	REX_STORE_U32(ctx.r1.u32 + 92, ctx.r10.u32);
	// addi r4,r29,12
	ctx.r4.s64 = ctx.r29.s64 + 12;
	// stw r7,80(r1)
	REX_STORE_U32(ctx.r1.u32 + 80, ctx.r7.u32);
	// addi r3,r1,92
	ctx.r3.s64 = ctx.r1.s64 + 92;
	// stw r5,84(r1)
	REX_STORE_U32(ctx.r1.u32 + 84, ctx.r5.u32);
	// stw r11,88(r1)
	REX_STORE_U32(ctx.r1.u32 + 88, ctx.r11.u32);
	// stw r31,112(r1)
	REX_STORE_U32(ctx.r1.u32 + 112, ctx.r31.u32);
	// bl 0x82cc4258
	ctx.lr = 0x82CC46D0;
	sub_82CC4258(ctx, base);
	// bl 0x8279d3b0
	ctx.lr = 0x82CC46D4;
	sub_8279D3B0(ctx, base);
	// cmpwi cr6,r3,0
	ctx.cr6.compare<int32_t>(ctx.r3.s32, 0, ctx.xer);
	// li r4,2
	ctx.r4.s64 = 2;
	// beq cr6,0x82cc46ec
	if (ctx.cr6.eq) goto loc_82CC46EC;
	// li r3,60
	ctx.r3.s64 = 60;
	// bl 0x8279cf88
	ctx.lr = 0x82CC46E8;
	sub_8279CF88(ctx, base);
	// b 0x82cc46f4
	goto loc_82CC46F4;
loc_82CC46EC:
	// li r3,4
	ctx.r3.s64 = 4;
	// bl 0x8279dd90
	ctx.lr = 0x82CC46F4;
	sub_8279DD90(ctx, base);
loc_82CC46F4:
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82cc4748
	if (ctx.cr6.eq) goto loc_82CC4748;
	// li r10,1280
	ctx.r10.u64 = ufc3::gpu::video::Width();
	// stw r31,0(r3)
	REX_STORE_U32(ctx.r3.u32 + 0, ctx.r31.u32);
	// li r11,720
	ctx.r11.u64 = ufc3::gpu::video::Height();
	// stw r31,4(r3)
	REX_STORE_U32(ctx.r3.u32 + 4, ctx.r31.u32);
	// stw r31,8(r3)
	REX_STORE_U32(ctx.r3.u32 + 8, ctx.r31.u32);
	// mr r29,r3
	ctx.r29.u64 = ctx.r3.u64;
	// stw r10,12(r3)
	REX_STORE_U32(ctx.r3.u32 + 12, ctx.r10.u32);
	// stw r11,16(r3)
	REX_STORE_U32(ctx.r3.u32 + 16, ctx.r11.u32);
	// stw r31,20(r3)
	REX_STORE_U32(ctx.r3.u32 + 20, ctx.r31.u32);
	// stw r31,24(r3)
	REX_STORE_U32(ctx.r3.u32 + 24, ctx.r31.u32);
	// stw r31,28(r3)
	REX_STORE_U32(ctx.r3.u32 + 28, ctx.r31.u32);
	// stw r10,32(r3)
	REX_STORE_U32(ctx.r3.u32 + 32, ctx.r10.u32);
	// stw r11,36(r3)
	REX_STORE_U32(ctx.r3.u32 + 36, ctx.r11.u32);
	// stw r31,40(r3)
	REX_STORE_U32(ctx.r3.u32 + 40, ctx.r31.u32);
	// stw r31,44(r3)
	REX_STORE_U32(ctx.r3.u32 + 44, ctx.r31.u32);
	// stw r31,48(r3)
	REX_STORE_U32(ctx.r3.u32 + 48, ctx.r31.u32);
	// stw r10,52(r3)
	REX_STORE_U32(ctx.r3.u32 + 52, ctx.r10.u32);
	// stw r11,56(r3)
	REX_STORE_U32(ctx.r3.u32 + 56, ctx.r11.u32);
	// b 0x82cc474c
	goto loc_82CC474C;
loc_82CC4748:
	// mr r29,r31
	ctx.r29.u64 = ctx.r31.u64;
loc_82CC474C:
	// lwz r3,112(r1)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82cc4760
	if (ctx.cr6.eq) goto loc_82CC4760;
	// li r4,2
	ctx.r4.s64 = 2;
	// bl 0x8279dfd0
	ctx.lr = 0x82CC4760;
	sub_8279DFD0(ctx, base);
loc_82CC4760:
	// stw r29,112(r1)
	REX_STORE_U32(ctx.r1.u32 + 112, ctx.r29.u32);
	// mr r4,r26
	ctx.r4.u64 = ctx.r26.u64;
	// lwz r3,64(r28)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r28.u32 + 64);
	// bl 0x82c4ea00
	ctx.lr = 0x82CC4770;
	sub_82C4EA00(ctx, base);
	// stw r3,0(r29)
	REX_STORE_U32(ctx.r29.u32 + 0, ctx.r3.u32);
	// lwz r11,112(r1)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// mr r4,r26
	ctx.r4.u64 = ctx.r26.u64;
	// stw r31,4(r11)
	REX_STORE_U32(ctx.r11.u32 + 4, ctx.r31.u32);
	// lwz r10,112(r1)
	ctx.r10.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r31,8(r10)
	REX_STORE_U32(ctx.r10.u32 + 8, ctx.r31.u32);
	// lwz r9,112(r1)
	ctx.r9.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r30,12(r9)
	REX_STORE_U32(ctx.r9.u32 + 12, ctx.r30.u32);
	// lwz r8,112(r1)
	ctx.r8.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r27,16(r8)
	REX_STORE_U32(ctx.r8.u32 + 16, ctx.r27.u32);
	// lwz r3,64(r28)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r28.u32 + 64);
	// lwz r7,112(r1)
	ctx.r7.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// addi r29,r7,20
	ctx.r29.s64 = ctx.r7.s64 + 20;
	// bl 0x82c4ea00
	ctx.lr = 0x82CC47A8;
	sub_82C4EA00(ctx, base);
	// stw r3,0(r29)
	REX_STORE_U32(ctx.r29.u32 + 0, ctx.r3.u32);
	// lwz r6,112(r1)
	ctx.r6.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// lis r5,-32236
	ctx.r5.s64 = -2112618496;
	// stw r30,24(r6)
	REX_STORE_U32(ctx.r6.u32 + 24, ctx.r30.u32);
	// lwz r3,112(r1)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// addi r4,r5,10860
	ctx.r4.s64 = ctx.r5.s64 + 10860;
	// stw r31,28(r3)
	REX_STORE_U32(ctx.r3.u32 + 28, ctx.r31.u32);
	// lwz r11,112(r1)
	ctx.r11.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r30,32(r11)
	REX_STORE_U32(ctx.r11.u32 + 32, ctx.r30.u32);
	// lwz r10,112(r1)
	ctx.r10.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r27,36(r10)
	REX_STORE_U32(ctx.r10.u32 + 36, ctx.r27.u32);
	// lwz r3,64(r28)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r28.u32 + 64);
	// lwz r9,112(r1)
	ctx.r9.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// addi r29,r9,40
	ctx.r29.s64 = ctx.r9.s64 + 40;
	// bl 0x82c4ea00
	ctx.lr = 0x82CC47E4;
	sub_82C4EA00(ctx, base);
	// stw r3,0(r29)
	REX_STORE_U32(ctx.r29.u32 + 0, ctx.r3.u32);
	// lwz r8,112(r1)
	ctx.r8.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// li r7,3
	ctx.r7.s64 = 3;
	// stw r31,44(r8)
	REX_STORE_U32(ctx.r8.u32 + 44, ctx.r31.u32);
	// lwz r6,112(r1)
	ctx.r6.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r31,48(r6)
	REX_STORE_U32(ctx.r6.u32 + 48, ctx.r31.u32);
	// lwz r5,112(r1)
	ctx.r5.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r30,52(r5)
	REX_STORE_U32(ctx.r5.u32 + 52, ctx.r30.u32);
	// lwz r4,112(r1)
	ctx.r4.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// stw r27,56(r4)
	REX_STORE_U32(ctx.r4.u32 + 56, ctx.r27.u32);
	// stw r7,116(r1)
	REX_STORE_U32(ctx.r1.u32 + 116, ctx.r7.u32);
	// bl 0x8279d3b0
	ctx.lr = 0x82CC4814;
	sub_8279D3B0(ctx, base);
	// cmpwi cr6,r3,0
	ctx.cr6.compare<int32_t>(ctx.r3.s32, 0, ctx.xer);
	// li r4,1
	ctx.r4.s64 = 1;
	// beq cr6,0x82cc482c
	if (ctx.cr6.eq) goto loc_82CC482C;
	// li r3,56
	ctx.r3.s64 = 56;
	// bl 0x8279cf88
	ctx.lr = 0x82CC4828;
	sub_8279CF88(ctx, base);
	// b 0x82cc4834
	goto loc_82CC4834;
loc_82CC482C:
	// li r3,4
	ctx.r3.s64 = 4;
	// bl 0x8279dd90
	ctx.lr = 0x82CC4834;
	sub_8279DD90(ctx, base);
loc_82CC4834:
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82cc4844
	if (ctx.cr6.eq) goto loc_82CC4844;
	// bl 0x82e828a8
	ctx.lr = 0x82CC4840;
	sub_82E828A8(ctx, base);
	// mr r31,r3
	ctx.r31.u64 = ctx.r3.u64;
loc_82CC4844:
	// addi r4,r1,80
	ctx.r4.s64 = ctx.r1.s64 + 80;
	// mr r3,r31
	ctx.r3.u64 = ctx.r31.u64;
	// bl 0x82e828f0
	ctx.lr = 0x82CC4850;
	sub_82E828F0(ctx, base);
	// lwz r3,112(r1)
	ctx.r3.u64 = REX_LOAD_U32(ctx.r1.u32 + 112);
	// cmplwi cr6,r3,0
	ctx.cr6.compare<uint32_t>(ctx.r3.u32, 0, ctx.xer);
	// beq cr6,0x82cc4864
	if (ctx.cr6.eq) goto loc_82CC4864;
	// li r4,2
	ctx.r4.s64 = 2;
	// bl 0x8279dfd0
	ctx.lr = 0x82CC4864;
	sub_8279DFD0(ctx, base);
loc_82CC4864:
	// mr r3,r31
	ctx.r3.u64 = ctx.r31.u64;
	// addi r1,r1,176
	ctx.r1.s64 = ctx.r1.s64 + 176;
	// b 0x82efc950
	__restgprlr_26(ctx, base);
	return;
}
