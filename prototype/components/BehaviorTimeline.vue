<script setup>defineProps({items:{type:Array,default:()=>[]}})</script>
<template><div v-if="!items.length" class="empty-line">开始演示后生成真实行为时间线</div><ol v-else class="behavior-timeline"><li v-for="(item,index) in items" :key="index" :class="item.status"><span></span><time>{{item.time}}</time><strong>{{item.label}}</strong></li></ol></template>
